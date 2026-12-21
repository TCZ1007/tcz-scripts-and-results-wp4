# C — How much drift correction buys in RGB-D / visual / 3DGS SLAM: loop-closure ablations, typical RGB-D odometry drift, pre-correction of given trajectories, and the scale that RGB-D cannot observe

Notes compiled 2026-12-21. They extend, and try not to repeat, the earlier notes [C_global_optimisation_in_slam.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/位姿图加回环处理漂移/C_global_optimisation_in_slam.md>) ("old C") and [D_drift_correction.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/D_drift_correction.md>) ("old D"), and the two reports [位姿图加回环处理漂移.md](<F:/ETH/Vision Algorithm/scripts-and-results/reports/位姿图加回环处理漂移.md>) and [先修位姿联合优化还是交替.md](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>). Where a number is already in those files I give it once, marked "(old C §x)" or "(old D §x)", so the writer has it in one place; everything else is new.

Conventions:
- **ATE** = RMSE of camera-centre error in cm after the alignment stated in brackets: **[SE(3)]** rigid, **[Sim(3)]** with scale, **[first-frames]** rigid fit to the first frames only, **[align?]** not stated in the source and not checked. MIPS-Fusion reports the *mean*, not the RMSE.
- **"Removed"** = (without − with) / without, computed by me from the published numbers.
- Status: **[PR]** peer-reviewed, **[pre]** arXiv preprint; † = venue from my background knowledge, not printed on the fetched page.
- **[PROJECT DATA]** = numbers from the task brief or the project's own reports, for comparison only.
- Tables were read from `pdftotext -layout` extractions of the original PDFs (downloaded to the session scratchpad `F:\Temp\claude\s\844278073277\scratchpad\driftC_dl\`, which may be cleared). Several tables came out with shifted columns; each time I say how I re-assigned the values (by matching the paper's own text or averages).
- 2026 preprints (LightSplat, D4GS, MyGO-Splat, Kyriazis) postdate my training data; I report only what the fetched PDFs say.

---

## 1. Loop closure / global BA ablations in 3DGS and neural SLAM: ATE and rendering with versus without

### Takeaway
Same-system ablations show loop closure (LC) or global BA removing **about 6–83 % of ATE, typically 40–70 %** (GO-SLAM ScanNet −24 % LC alone, −39 % with full BA; Loopy-SLAM Replica −58 %; MIPS-Fusion −6 to −83 % per scene, with 2 of 6 ScanNet scenes failing outright without LC; LightSplat fr1/desk −59 / −69 %; MyGO-Splat Replica −42 %; D4GS TUM five-sequence mean only −10 %; PLGSLAM's global BA −5.5 %). On the two sequences that matter here the effect is small whenever the tracker is already good: Loopy-SLAM vs its no-LC parent Point-SLAM removes 13 % on fr1/desk, 2 % on fr3/office and makes fr2/xyz 24 % worse; the absolute ATE after LC on fr1/desk is 1.5–3.8 cm [SE(3)]. Rendering gains from LC on TUM are reported by only two papers: **+2.3 to +3.0 dB on fr1/desk (LightSplat)** and **+0.41 dB averaged over five TUM sequences (D4GS)**, with one fr3/long_office revisit view going from 15.05 to 26.13 dB. On Replica, where drift is tiny, LC is worth +0.38 dB (MyGO-Splat). The large rendering gains (+1.6 to +7.6 dB) come from moving or deforming the map after the pose update, not from the pose update itself. Published RGB-D ATE is SE(3)-aligned; I verified this in the evaluation code of five systems.

### Cited Findings

**Same-system or same-pipeline ablations (new unless marked)**

| System (input) | Data | Without | With | Removed | Rendering / depth effect | Align | Source |
|---|---|---|---|---|---|---|---|
| LightSplat (RGB-D) [pre, Sep 2026] | TUM fr1/desk | sparse map, no LC: 6.54 | + LC: 2.70 | 59 % | PSNR 18.6 → 20.9, SSIM 0.74 → 0.82, LPIPS 0.41 → 0.34 | [align?] | [LightSplat Table VI](https://arxiv.org/abs/2609.07274) |
| same | TUM fr1/desk | sparse map + map-refinement thread, no LC: 6.54 | full: 2.02 | 69 % | PSNR 18.7 → 21.7, SSIM 0.76 → 0.85, LPIPS 0.40 → 0.32 | [align?] | same |
| D4GS (monocular + learned metric depth, ORB-SLAM3 loop pipeline) [pre, 2026] | TUM, mean of 5 hand-held sequences incl. fr1_desk and fr3_long_office_household | 6.62 | 5.97 | 9.8 % | PSNR 22.95 → 23.36, SSIM 0.819 → 0.828, LPIPS 0.293 → 0.283; Fig. 5, one fr3_long_office revisit view: 15.05 dB without vs 26.13 dB with LC | [align?] | [D4GS Table 6, Fig. 5](https://arxiv.org/abs/2610.36853) |
| MyGO-Splat (RGB-only) [pre, Jun 2026] | Replica, 8-scene mean | 0.45 | 0.26 | 42 % | PSNR 37.95 → 38.33; Acc 1.82 → 1.54 cm; Comp 4.12 → 3.69 cm | [align?] | [MyGO-Splat Table IV](https://arxiv.org/abs/2606.29738) |
| GO-SLAM (RGB-D) [PR, ICCV 2023] | ScanNet, 8 scenes | 11.59 (30 FPS) | LC 8.83 (20 FPS); full BA 7.11 (12 FPS); both 7.02 (10 FPS) | 24 % / 39 % / 39 % | none reported | [align?] | [GO-SLAM Table 8](https://arxiv.org/abs/2309.02436) |
| Loopy-SLAM (RGB-D) [PR, CVPR 2024†] | Replica, 8 scenes, LC disabled in the same system | 0.69 | 0.29 | 58 % | — | [SE(3)] (code) | [Loopy-SLAM Table 10](https://arxiv.org/abs/2402.09944) (also old C §2) |
| Loopy-SLAM vs Point-SLAM (same tracker and mapper, Point-SLAM has no LC) | ScanNet Avg-6 / Avg-9 | 12.2 / 14.3 | 7.7 / 7.7 | 37 % / 46 % | Replica rendering (all 8 scenes): PSNR 35.17 → 35.47, SSIM 0.975 → 0.981, LPIPS 0.124 → 0.109 | [SE(3)] | [Loopy-SLAM Tables 3, 4](https://arxiv.org/abs/2402.09944) |
| same | TUM fr1/desk; fr3/office; fr2/xyz; fr1/room; 5-seq mean | 4.34; 3.48; 1.31; 30.92; 8.92 | 3.79; 3.41; 1.62; 7.03; 3.85 | 13 %; 2 %; **−24 %**; 77 %; 57 % | — | [SE(3)] | [Loopy-SLAM Table 2](https://arxiv.org/abs/2402.09944) (old C §2) |
| MIPS-Fusion (RGB-D) [PR, ACM TOG 2023] | ScanNet 0000 / 0106 / 0181 / 0011 | 27.5 / 35.5 / 15.1 / 15.4 | 7.9 / 9.7 / 14.2 / 7.5 | 71 / 73 / 6 / 51 % | — | [SE(3)], **mean** error | [MIPS-Fusion Table 1](https://arxiv.org/abs/2308.08741) |
| same | ScanNet 0169, 0207 | tracking failed | 9.7, 7.8 | — | — | same | same |
| same | FastCaMo-Synth Apartment_1 / Hotel_0 / Office_0 / Room_0 | 13.9 / 10.3 / 6.6 / 28.0 | 7.0 / 4.8 / 3.6 / 4.8 | 50 / 53 / 45 / 83 % | — | same | same |
| PLGSLAM (RGB-D) [PR, CVPR 2024†], "w/o local-to-global BA" | NICE-SLAM Apartment | RMSE 6.591, mean 5.874 | 6.228, 5.574 | 5.5 % | Acc 12.435 → 11.086 cm; Comp 4.181 → 3.261 cm; Comp. ratio 83.47 → 85.36 % | [align?] | [PLGSLAM Table 5 (HTML)](https://arxiv.org/html/2312.09866) |
| GLC-SLAM (RGB-D) [pre†] | Replica room0, four rows of LC × keyframe-selection ablation | rows: 0.29 / 0.26 / 0.27 / 0.20 | — | up to 31 % if row 1 is "neither" | depth L1 0.61 / 0.61 / 0.60 / 0.57 cm; F1 88.8 / 89.0 / 89.1 / 89.3 % | [align?] | [GLC-SLAM Table VII](https://arxiv.org/html/2409.10982) |

- LightSplat's Table VI lost its checkmark columns; I assigned rows from the text: Row 1 is pure VO (10.24 cm, 5.0 Hz), Row 2 adds the sparse map (6.54 cm), Row 3 is "without refinement" (sparse map + LC), Row 4 is "without LC" (sparse map + refinement thread), Row 5 is the full system; the text says LC reduces ATE "by nearly 70% (from 6.54 cm to 2.02 cm)" and the refinement thread lifts PSNR "from 20.9 dB to 21.7 dB". Old C §2 read the same table as 6.54 → 2.70 → 2.02 (Rows 2 → 3 → 5); both readings are consistent. Its PSNR evaluation views are not stated in the text I extracted. — [LightSplat](https://arxiv.org/abs/2609.07274)
- D4GS: "Averaged over the five sequences, enabling loop closure improves PSNR by 0.41 dB and reduces ATE from 6.62 to 5.97 cm (-9.8%)"; "loop closure reduces ghosting and floating artifacts caused by misaligned surfaces in revisited regions" (Fig. 5 caption, on fr3_long_office). It runs fr1_desk (596 frames) and fr3_long_office_household (2488 frames) in full. — [D4GS](https://arxiv.org/abs/2610.36853)
- MyGO-Splat states that LC "maintains trajectory consistency and high localization accuracy during long-sequence operation, while having only a minor impact on local rendering metrics such as PSNR". — [MyGO-Splat](https://arxiv.org/abs/2606.29738)
- GO-SLAM's ablation is explicitly "with RGB-D input"; "Our efficient LC significantly reduces drift with negligible speed reduction. Introducing Full BA slows down GO-SLAM, but improves global pose estimation significantly." Row labels were scrambled in extraction; the value order 11.59 / 8.83 / 7.11 / 7.02 with FPS 30 / 20 / 12 / 10 matches the text and old C §2. — [GO-SLAM](https://arxiv.org/abs/2309.02436)
- Loopy-SLAM: on ScanNet "loop closure is triggered once every 151 frames" on average (47 pose-graph optimisations on scene 0000's 5,578 frames); disabling LC but keeping submaps "does not lead to a substantial drop in tracking accuracy compared to Point-SLAM". ScanNet "uses poses from BundleFusion" as ground truth. — [Loopy-SLAM](https://arxiv.org/abs/2402.09944)
- LoopSplat warns that ScanNet ground truth has visible "distortions at the desk … indicating accuracy limitations of ScanNet ground truth poses". — [LoopSplat Fig. 4](https://arxiv.org/abs/2408.10154)
- MIPS-Fusion's "No LC" means "No loop closure optimization of submaps is conducted"; ATE is "the mean of pose differences of all frames" after the trajectory "is first rigidly aligned to the ground truth". — [MIPS-Fusion](https://arxiv.org/abs/2308.08741)
- PLGSLAM: "The local-to-global BA can significantly reduce the growing cumulative error". The paper does not say how ATE is aligned. — [PLGSLAM](https://arxiv.org/html/2312.09866)
- GLC-SLAM's checkmarks are lost in both the PDF and the arXiv HTML, so the rows cannot be assigned; the text says only that "the absence of loop closure significantly degrades tracking accuracy and reduces robustness". — [GLC-SLAM](https://arxiv.org/html/2409.10982)
- NGEL-SLAM (RGB-D, feature tracking with LC) [PR, ICRA 2024†] has only a qualitative LC ablation (Fig. 7, "before LC / after LC / after fine-tuning"). Its map fine-tuning after LC, on Replica: depth L1 1.34 → 1.28 cm, PSNR 28.39 → 29.53 dB, SSIM 0.837 → 0.864, LPIPS 0.203 → 0.156. TUM ATE: fr1/desk 1.5, fr2/xyz 0.5, fr3/office 1.0 cm [align?]. — [NGEL-SLAM Tables II, V](https://arxiv.org/abs/2311.09525)
- MAGiC-SLAM (multi-agent) [PR, CVPR 2025†] has no LC on/off ablation, but shows that loop-edge quality matters: NetVLAD instead of DINOv2 retrieval raises ATE 0.900 → 1.363 cm (AriaMultiagent) and 0.252 → 0.351 cm (ReplicaMultiagent); registering Gaussian means instead of input point clouds for loop constraints gives 5.621 vs 0.985 cm (Aria room0). — [MAGiC-SLAM Table 7, Table F.1](https://arxiv.org/abs/2411.16785)
- Checked and found **no LC on/off ablation** in: Photo-SLAM (loop closing inherited from ORB-SLAM3), CG-SLAM (no LC; sliding-window BA), GLORIE-SLAM and Splat-SLAM (they ablate map deformation, not LC), DROID-Splat, and LoopSplat (only online-vs-offline LC and registration variants). — [Photo-SLAM](https://arxiv.org/abs/2311.16728); [CG-SLAM](https://arxiv.org/abs/2403.16095); [GLORIE-SLAM](https://arxiv.org/abs/2403.19549); [Splat-SLAM](https://arxiv.org/abs/2405.16544); [DROID-Splat](https://arxiv.org/abs/2411.17660); [LoopSplat](https://arxiv.org/abs/2408.10154)

**Already in old C §2 / old D §2 (one line each, fractions added)**
- DVO-SLAM (RGB-D): fr1 average ATE 0.19 → 0.07 m (63 % removed) from frame-to-frame to keyframes + pose graph; ElasticFusion (RGB-D): fr1/desk 2.2 → 2.0 (9 %), fr3/office 2.5 → 1.7 (32 %), fr2/xyz 1.4 → 1.1 (21 %), from local model-to-model closures only. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf); [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf)
- DROID-VO → DROID-SLAM (monocular, [Sim(3)]): fr1/desk 5.20 → 1.80 (65 %), fr2/xyz 10.7 → 0.5 (95 %), fr3/office 7.30 → 2.80 (62 %); MASt3R-SLAM (mono, calibrated) TUM fr1 nine-sequence mean 0.064 → 0.030 m (53 %). — [MonoGS Table 1](https://arxiv.org/abs/2312.06741); [MASt3R-SLAM](https://arxiv.org/abs/2412.12392)
- HI-SLAM2 (mono; the current PDF is marked "Published in IEEE Transactions on Robotics", DOI 10.1109/TRO.2025.3626627, so no longer only a preprint) Replica 0.42 → 0.33 (21 %, online PGBA) → 0.26 (38 %, plus joint pose + map refinement; PSNR 37.25 → 38.71); Zhu et al. synthetic room3n1 0.568 → 0.285 (50 %) with PSNR 36.31 → 36.01 (PGO only) → 39.57 (with Gaussian update); gtsam-splatfactors fr1/desk 18.9 → 11.3 (40 %). — [HI-SLAM2](https://arxiv.org/abs/2411.17982); [Zhu et al.](https://arxiv.org/abs/2409.20111); [GTSAM blog](https://gtsam.org/2026/08/04/gaussian-splatting-slam.html)
- LoopSplat: closing loops only at the end of the sequence gives TUM mean 12.54 cm vs 3.33 cm online (ScanNet 15.27 vs 8.39). — [LoopSplat Table E.4](https://arxiv.org/abs/2408.10154)

**Where the rendering gain comes from: map update after the pose update (new detail)**
- Splat-SLAM, Replica office0, PSNR without vs with Gaussian deformation after 0 / 0.5K / 1K / 2K final refinement iterations: 22.86 vs 30.50, 34.30 vs 39.87, 37.66 vs 40.59, 37.86 vs 41.20 dB; render depth L1 8.84 vs 6.55, 3.49 vs 2.37, 2.64 vs 2.34, 2.60 vs 2.40 cm. So the deformation advantage shrinks from 7.6 dB to 3.3 dB as refinement runs longer. — [Splat-SLAM Table S15](https://arxiv.org/abs/2405.16544)
- Splat-SLAM, ScanNet seven-scene mean: PSNR 27.95 → 29.58 dB; depth L1 15.58 → 15.28 cm. The extracted row labels for depth L1 were misaligned; I assigned them by recomputing both seven-scene means from the per-scene values and using the paper's statement that deformation gives "lower depth L1 error". — [Splat-SLAM Table S16](https://arxiv.org/abs/2405.16544)
- GLORIE-SLAM, Replica, without vs with deformable neural point cloud: PSNR 25.52 → 30.89 dB, depth L1 9.21 → 3.55 cm (old C §2). — [GLORIE-SLAM Table 6](https://arxiv.org/abs/2403.19549)

**Alignment used by published RGB-D ATE (closes a gap in old D §4)**
- MonoGS `utils/eval_utils.py`: `trajectory.align_trajectory(traj_est, traj_ref, correct_scale=monocular)`, so RGB-D runs are **[SE(3)]** and monocular runs **[Sim(3)]**. — [MonoGS code](https://github.com/muskie82/MonoGS/blob/main/utils/eval_utils.py)
- LoopSplat `src/utils/eval_utils.py` line 52 passes the same `correct_scale=monocular` flag. — [LoopSplat code](https://github.com/GradientSpaces/LoopSplat/blob/main/src/utils/eval_utils.py)
- SplaTAM `utils/eval_helpers.py`: `align(model, data)` "using the method of Horn (closed-form)", returning only rotation and translation. — [SplaTAM code](https://github.com/spla-tam/SplaTAM/blob/main/utils/eval_helpers.py)
- Point-SLAM and Loopy-SLAM `src/tools/eval_ate.py`: TUM-style `align(model, data)`, with a fixed `--scale` argument whose default is 1.0. — [Point-SLAM code](https://github.com/eriksandstroem/Point-SLAM/blob/main/src/tools/eval_ate.py); [Loopy-SLAM code](https://github.com/eriksandstroem/Loopy-SLAM/blob/main/src/tools/eval_ate.py)
- Gaussian-SLAM `src/evaluation/evaluate_trajectory.py`: `align(model, data)` and `align_trajectories`, with no scale term anywhere in the file. — [Gaussian-SLAM code](https://github.com/VladimirYugay/Gaussian-SLAM/blob/main/src/evaluation/evaluate_trajectory.py)
- GO-SLAM's repository has no evaluation script I could find (only `src/trajectory_filler.py`), so its RGB-D alignment is unverified. RTAB-Map's TUM numbers are an exception: maps "scaled to minimize the error against the ground truth" (old C §1). — [RTAB-Map](https://arxiv.org/abs/2403.06341)
- The principle behind these choices: align only over the unobservable degrees of freedom, i.e. a similarity transform for monocular, a rigid-body transform for stereo (metric) and a 4-DoF yaw-plus-translation transform for visual-inertial systems. — [Zhang & Scaramuzza 2018, Table I](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)

### Inferences
- **The fraction removed depends mostly on how bad the no-LC baseline is, and how loopy and long the sequence is.** Where the baseline tracker is already 1.3–4.3 cm on fr1/desk or fr3/office, LC removes 2–32 % (Loopy vs Point-SLAM, ElasticFusion). Where the baseline is 6–35 cm (LightSplat, MIPS-Fusion, GO-SLAM ScanNet, DROID-VO) it removes 40–83 %. The residual after LC on fr1/desk across RGB-D systems is 1.5–3.8 cm [SE(3)] (old C §1–§2), so LC does not drive these sequences below about 1.5 cm.
- **LC can make short, loop-free sequences slightly worse** (Loopy-SLAM on fr2/xyz +0.31 cm, +24 %). This is the literature counterpart of the project's dead zone, which leaves clean inputs unchanged [PROJECT DATA].
- **Comparison with the project [PROJECT DATA].** The project's heading-drift correction removes 87 % (fr1, 1.39 → 0.18 cm) and 86 % (fr3, 4.82 → 0.66 cm) of the unaligned centre error and recovers 92 % / 79 % of the PSNR loss. That is at the top of the literature range (upper end: MIPS-Fusion Room_0 83 %, DROID mono fr2/xyz 95 %). The comparison is not like-for-like, for three reasons:
  1. The project's drift is synthetic and has exactly the 3-parameter form that the correction fits, whereas real odometry error also contains high-frequency components that no loop closure removes.
  2. The project scores unaligned errors and renders held-out views at the given motion-capture poses. The SLAM papers report SE(3)/Sim(3)-aligned ATE and render at their own estimated poses, so their PSNR gain measures map self-consistency (no ghosting at revisits), not registration to the reference.
  3. In the SLAM papers, LC also helps the online tracker that follows; offline pre-correction gets no such feedback.
- **What a fair literature anchor for "PSNR from LC on TUM" looks like:** +2.3 to +3.0 dB on fr1/desk (LightSplat, keyframe-style evaluation) and +0.41 dB on a five-sequence mean (D4GS). The single fr3_long_office view in D4GS (+11 dB) shows the mechanism the project relies on: misalignment at a revisit causes ghosting. Using the project's own sensitivity of ~1.3 dB/cm (from the earlier report) on its 1.2 / 4.2 cm heading-drift reductions predicts about 1.6 / 5.4 dB, of the same order as the 3.4 / 4.2 dB the project recovered (92 % of 3.74 dB, 79 % of 5.29 dB; loss values from the earlier report). This is a back-of-envelope consistency check, not evidence.
- **Map update matters more than the pose update when a map already exists** (Splat-SLAM, GLORIE-SLAM, Zhu et al.). The project trains from scratch on corrected, frozen cameras, so it gets the full "map update" benefit by construction. Splat-SLAM's shrinking advantage (7.6 → 3.3 dB with more refinement) suggests that, with enough training on corrected poses, much of the deformation benefit is recovered anyway.

### Gaps
- No RGB-D 3DGS paper reports a same-system LC on/off **ATE on fr3/long_office_household** alone. D4GS shows only an fr3 example view, and its ATE is a five-sequence mean from monocular + depth-prior input.
- No paper reports **held-out-view PSNR at ground-truth poses without alignment** with and without LC (the project's protocol). SLAM papers also never report the "PSNR with ground-truth poses" upper bound needed to express LC's gain as a fraction of the loss.
- GLC-SLAM's ablation rows are unassignable. The ATE alignment and rendering views of LightSplat, D4GS, MyGO-Splat, PLGSLAM, GO-SLAM and GLC-SLAM were not found.
- ScanNet "ground truth" is BundleFusion's estimate with visible distortions, so cm-level ScanNet ATE differences are not meaningful (Loopy-SLAM, LoopSplat).

---

## 2. Typical drift of RGB-D odometry on these TUM sequences, and which component dominates the position error

### Takeaway
Frame-to-frame RGB-D odometry on fr1/desk has a per-second relative pose error (RPE) of about **2.6–6.8 cm/s and 2.1–2.3 °/s**. Against the sequence's mean motion of 0.413 m/s and 23.3 °/s, that is roughly 6–16 % of distance and about 10 % of rotation per second. Per-frame medians are 5.3 mm and 0.0065° for dense RGB-D odometry, about half of GICP's 10.3 mm and 0.0154°. Keyframes plus pose-graph optimisation reduce the fr1/desk RPE from 3.6 to 2.4 cm/s (−33 %). Whole-sequence error without loop closure is 1.5–5.7 cm ATE on fr1/desk and fr3/office [SE(3)]; a KinectFusion-style ICP tracker reaches 31–91 cm on the longer fr1/room and fr1/360. No source gives a long-horizon heading-drift rate (°/m) for RGB-D odometry on TUM. On which component dominates:
- The TUM authors say rotational errors "show up as translational errors".
- Olson et al. show that camera-only ego-motion grows super-linearly because of orientation error, and linearly once heading is fixed by an absolute sensor.
- Real ARKit VIO drift (gravity fixes roll and pitch) is translation-dominated.

The project's injected drifts are 1–2 orders of magnitude below per-second odometry RPE but at the level of whole-sequence no-LC ATE.

### Cited Findings

**Sequence statistics** — [TUM download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)

| Sequence | Duration | Length | Mean speed | Mean angular speed | Extent | Sensor |
|---|---|---|---|---|---|---|
| fr1/desk | 23.40 s | 9.263 m | 0.413 m/s | 23.327 °/s | 2.42 × 1.34 × 0.66 m | Kinect (fr1 unit) |
| fr3/long_office_household | 87.09 s | 21.455 m | 0.249 m/s | 10.188 °/s | 5.12 × 4.89 × 0.54 m | "The Asus Xtion sensor" |

**What RPE measures** — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf) [PR, IROS 2012]
- With Δ = 1 frame, RPE "gives the drift per frame"; Δ = 30 "gives the drift per second on a sequence recorded at 30 Hz"; Δ = n (start vs end) is "a common (but poor) choice", because "it penalizes rotational errors in the beginning of a trajectory more than towards the end".
- "usually we found the comparison by translational errors to be sufficient (as rotational errors show up as translational errors when the camera is moved)".
- RPE and ATE "are strongly correlated"; "we never encountered a substantial difference between the situations in which RPE and ATE were used".

**Per-frame and per-second drift of frame-to-frame RGB-D odometry**

| Source | Method | fr1/desk | Other sequences | Notes |
|---|---|---|---|---|
| [Steinbrücker et al. 2011](https://cvg.cit.tum.de/_media/spezial/bib/steinbruecker_sturm_cremers_iccv11.pdf) [PR, ICCV workshop] | dense photometric RGB-D VO vs GICP | per-frame median 5.3 mm and 0.0065° vs 10.3 mm and 0.0154° | fr2/desk 1.5 mm and 0.0027° vs 6.2 mm and 0.0060° | GICP 7.52 s per match; dense VO "outperforms GICP when k is small, i.e., k < 5 for freiburg1/desk" |
| [Kerl, Sturm, Cremers ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf) [PR] | DVO, robust t-distribution weights + temporal prior | per-second translational RPE RMSE 0.0491 or 0.0687 m/s (see note) | fr2/desk 0.0188, fr2/desk-with-person 0.0345 m/s; four-desk mean 0.0428 vs 0.2425 m/s for the 2011 "reference" | "RMSE of the drift in meters per second"; single CPU core of an i5 |
| [Kerl, Sturm, Cremers IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) [PR] | DVO frame-to-frame / frame-to-keyframe / keyframe + pose-graph optimisation | 0.036 / 0.030 / 0.024 m/s | fr1/desk2 0.049 / 0.055 / 0.050; fr1/room 0.058 / 0.048 / 0.043; fr1/360 0.119 / 0.119 / 0.092 m/s | over all fr1 sets, keyframes −16 %, PGO −20 % on average |
| [Proença & Gao 2017](https://arxiv.org/abs/1705.06516) [pre] | 3D–3D point odometry (deterministic / probabilistic), points + planes | 43 mm / 2.3°; 38 mm / 2.2°; 37 mm / 2.1° per second | fr1/360: 109 / 3.7, 86 / 3.5, 73 / 2.9 | best published frame-to-frame method "that use[s] neither loop closure detection nor map optimization": 26 mm on fr1/desk, 84 mm on fr1/360 |
| [Lee, Son, Kim 2019](https://arxiv.org/abs/1907.08388) [pre†] | re-runs: DVO, ORB-VO | DVO 0.0675 m/s; ORB-VO 0.0409 m/s | — | RPE "with a one second drift"; columns shifted in extraction (see note) |

- Note on Kerl ICRA 2013: in the extracted Table III, the header reads "fr1/desk2, fr1/desk", but the velocity row reads 0.413, 0.426 m/s, which TUM assigns to fr1/desk and fr1/desk2 respectively; so the two fr1 columns (0.0687, 0.0491) cannot be assigned with certainty. I identified the method rows by checking that each row's four-sequence mean reproduces Table IV (e.g. 0.0687 + 0.0491 + 0.0188 + 0.0345 → 0.0428). — [Kerl ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- Note on Lee et al.: the ORB-VO, BaMVO and Joint-VO-SF columns appear one line below their row in the extraction. With that shift, fr1/desk is DVO 0.0675 and ORB-VO 0.0409 m/s, which matches an independent search-engine extraction of the same table. — [Lee et al. 2019](https://arxiv.org/abs/1907.08388)

**Whole-sequence error without loop closure**
- KinFu (open-source KinectFusion-style frame-to-model ICP, no LC), ATE in m [SE(3), TUM tools]: fr1/xyz 0.026, fr1/rpy 0.133, fr1/desk 0.057, fr1/desk2 0.420, fr1/room 0.313, fr1/360 0.913, fr1/teddy 0.154, fr1/plant 0.598. DVO-SLAM (with LC) on the same sequences: 0.011–0.083 m, including fr1/desk 0.021 and fr3/office 0.035. — [DVO-SLAM Table III](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- Already in old C (all [SE(3)] where code-verified above), fr1/desk / fr3/office ATE in cm for systems without LC: ElasticFusion frame-to-model only 2.2 / 2.5; MonoGS 1.50 / 1.49; CG-SLAM 2.43 / 2.45; Gaussian-SLAM 2.6 / 4.6; GS-ICP SLAM 2.7 / 2.7; SplaTAM 3.35 / 5.16; Point-SLAM 4.34 / 3.48. — [old C §1–§2](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/位姿图加回环处理漂移/C_global_optimisation_in_slam.md>)
- RTAB-Map's ATE with different odometry front ends **and** its own loop closure, maps scale-fitted to ground truth, fr1/desk / fr3/office: F2F 7.2 / 2.6, F2M 2.9 / 2.1, DVO 5.9 / 10.8, Fovis 4.8 / 5.1, ORB-SLAM2 odometry 1.9 / 1.7 cm. Fast rotation in fr1 causes poor RGB–depth synchronisation, "causing bad motion estimations". — [RTAB-Map Table 6](https://arxiv.org/abs/2403.06341)

**Which component dominates the position error**
- "a system based on only camera ego-motion estimates will accumulate errors with super-linear growth in the distance traveled, owing to increasing orientation errors. When an absolute orientation sensor is incorporated, the error growth can be reduced to a linear function of the distance traveled." With the absolute orientation sensor the error was "below 1% of the distance traveled" (210 stereo pairs). [PR, RAS 2003; CVPR 2000] — [Olson et al. 2003 abstract](https://faculty.washington.edu/cfolson/abstracts/ras03.html); [Olson et al. 2000 abstract](https://faculty.washington.edu/cfolson/abstracts/cvpr00b.html)
- Real ARKit VIO drift on LaMAR, each chunk rigidly registered to ground truth on its first ten frames [first-frames], with medians:
  - 10 s chunks: 0.31° and 2.8 cm;
  - 60 s chunks: 0.53° and 17 cm (90th percentile 1.1° and 38 cm; worst frames 70 cm);
  - over five minutes, rotation "saturates at 3.5° mean (5.9° worst frame) while translation reaches 2.8 m mean".

  The paper calls this "rotationally small and translation-dominated" and "a translation-drift regime whose rotations sit near the evaluation floor". [pre, 2026] — [Kyriazis 2026, Table 9](https://arxiv.org/abs/2608.21008)
- For visual-inertial systems, drift occurs only in x, y, z and yaw (roll and pitch observable from gravity), which is why VINS-Mono uses a 4-DoF pose graph (old D §3). — [VINS-Mono](https://arxiv.org/abs/1708.03852); [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)

### Inferences
- **Per-second RPE is not a drift rate to extrapolate.** If fr1/desk's 2.2 °/s were accumulated linearly over 23.4 s it would give about 51° of heading error. Even as a random walk it would give about 10.5° (2.2 × √23.4). Either would imply decimetres of ATE, yet no-LC systems reach 1.5–5.7 cm. Most of the per-second error is therefore short-term (per-frame) error that does not accumulate. The quantity comparable to the project's drift levels is whole-sequence no-LC ATE.
- **Project drift vs real odometry [PROJECT DATA].**
  - **Heading.** 0.165 °/m on fr1 gives 0.165 × 9.263 = 1.53° in total (0.068 °/s at the mean speed); 0.098 °/m on fr3 gives 0.098 × 21.455 = 2.10° (0.024 °/s). These rates are 30–90× smaller than the per-second rotational RPE of frame-to-frame odometry.
  - **Position.** The resulting centre errors (1.39 / 4.82 cm unaligned; about 0.7–2.4 cm shape error after SE(3) alignment, from the earlier report) sit inside the 1.5–5.7 cm whole-sequence ATE of systems without loop closure.
  - **Translation random walk.** At 1.98 / 3.25 cm it is likewise at the level of a good no-LC tracker (MonoGS 1.5 cm, GS-ICP 2.7 cm). The injected degradations are therefore realistic in magnitude but much smoother than real odometry error.
- **Lever arm explains why the same heading error costs more on fr3.** A heading error θ moves later positions by about θ × (distance from where the error accrued). The trajectory extents give an upper bound per degree of about 4 cm on fr1/desk (2.42 m) and about 9 cm on fr3 (5.12 m). This matches the project's fr3 yaw drift producing 3.5× the fr1 centre error despite a lower per-metre rate.
- **For camera-only RGB-D odometry, all three rotation axes drift** (no gravity reference). The VIO finding "translation-dominated, rotation small" therefore does not transfer to TUM RGB-D. Olson's camera-only result (orientation error drives super-linear growth) is the relevant one, and it supports making heading the primary drift parameter.

### Gaps
- No paper found reports a long-horizon heading-drift rate (°/m, or RPE over Δ of tens of seconds) for RGB-D odometry on fr1/desk or fr3/long_office_household. None decomposes TUM ATE into heading-induced and translation-induced parts.
- ORB-SLAM2 RGB-D with its loop closing disabled on these sequences was not found; only "ORB-VO" re-runs (Lee et al.) and RTAB-Map with ORB-SLAM2 odometry plus its own loop closure.
- The fr1/desk vs fr1/desk2 column assignment in Kerl ICRA 2013 Table III is ambiguous in the extraction.

---

## 3. Correcting an externally given drifted trajectory before mapping, and studies that inject synthetic drift

### Takeaway
I found only one study that pre-corrects a **real drifted trajectory supplied from outside** (on-device ARKit odometry) and reports numbers [pre, 2026]. Sparse refinement reduced translation error on a drifted 60 s chunk from **27.7 to 18.6 cm (−33 %)**, left rotation unchanged (0.60 → 0.59°), and **cost about +2 cm on chunks already at the accuracy floor** (4–6 → 6–8 cm). At nominal weight its orientation prior "pins our solve to a drifted prior", and no variant recovered the metric anchor. No study was found that injects heading, scale or translation-random-walk drift into camera poses and measures how much a NeRF/3DGS pipeline (or an offline pose graph) removes; the earlier rounds reached the same conclusion. The closest synthetic evidence:
- **Strasdat et al. 2010 (scale drift).** A 6-DoF loop closure "closes the loop but leaves the scale drift unchanged"; a 7-DoF similarity graph fixes relative scale but not absolute scale.
- **Kyriazis's synthetic perturbations.** These carry a net rigid offset per seed that no refinement removes.
- **Basso et al. 2018 (sensor-level pre-correction).** Correcting depth before visual odometry halves the whole-path drift.

### Cited Findings
- **Kyriazis 2026, real drift (LaMAR, ARKit)** [pre] — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
  - Setup: the plain sparse solve was run on seven 60 s CAB chunks re-sampled at 10 Hz (200 frames each).
  - Table 9, lower block (prior → refined; the extraction shifted these cells, and I re-assigned them by row so that the text's "pays where drifted, costs a little at the floor" holds):
    - drifted chunk, translation: 27.7 → 18.6 cm (−9.1);
    - "at-floor" chunks, translation: 4–6 → 6–8 cm (+2);
    - all seven chunks, rotation: 0.60 → 0.59°.
  - "Refinement pays exactly where the prior has drifted away from its floor, and costs a little where the prior is already at it."
  - "along-trajectory metric drift is weakly observable to epipolar residuals when the gauge is anchored to the drifted trajectory itself."
  - "At its nominal weight the orientation prior pins our solve to a drifted prior, and dropping it helps exactly where drift is large while destabilizing a corridor-aliased capture, so the weight belongs with an assessment of prior quality rather than with a single default."
  - On the coarsest window (240 s, 3.1 / 1.9 m) "the scene is recoverable up to Sim(3), but no arm recovers the metric anchor itself, which is localization rather than refinement".
  - "The captures' lidar depth as a translation anchor remains future work."
- **Kyriazis 2026, synthetic perturbations** — [Kyriazis 2026, §4.9–4.10, Table 8](https://arxiv.org/abs/2608.21008)
  - "a given seed imposes a net rigid drift shared across scenes, and neither arm removes it, one because it is anchored to priors carrying that drift and the other because it registers onto them."
  - Absolute frame, no alignment, at the 16° / 80 mm perturbation level:
    - the prior itself: 16.00° / 80 mm;
    - refined from it: 2.17° / 12 mm (GNC) and 2.20° / 11 mm (prior-position mapping);
    - annealed re-triangulation: 16.04° / 297 mm absolute, but 0.25° once Sim(3)-aligned.
  - "Sim(3) alignment with scale, the standard protocol, forgives exactly the gauge and scale that a metric AR prior exists" to provide.
- **Strasdat, Montiel, Davison 2010** (monocular, Keble College loop, 766 keyframes) [PR, RSS 2010] — [Strasdat et al. 2010](https://www.roboticsproceedings.org/rss06/p10.pdf)
  - At loop closure, "A relative scale change of 1 : 0.37 was detected".
  - "A traditional 6 DoF graph optimisation … closes the loop but leaves the scale drift unchanged which leads to a deformed trajectory". A 6-DoF optimisation "would efficiently correct translational and rotational drift, it would not deal with scale drift".
  - The 7-DoF Sim(3) pose graph fixes this. In simulation, scale drift grows with image noise, and "If we define the first pose as our origin, there is still a scale ambiguity".
- **Basso, Menegatti, Pretto 2018** (Kinect 1 on a Pioneer 3-AT along a known trajectory; depth undistorted and globally corrected *before* odometry) [PR, T-RO] — [Basso et al. 2018, Table V](https://arxiv.org/abs/1701.05748)
  - Whole-path drift RMSE: DVO 0.3371 → 0.1589 m (−53 %); OFVO 0.3530 → 0.2501 m (−29 %).
  - "The trajectory estimated using the original data tends to diverge also due to a sort of 'scale drift' effect".
- **Zhou & Koltun 2014 (SLAC)**: "KinectFusion suffers from drift due to distortions in the data and is unable to cleanly close the loop"; calibration "reduces drift such that the loop is closed cleanly without explicit loop closure detection". [PR, CVPR 2014] — [SLAC](https://openaccess.thecvf.com/content_cvpr_2014/papers/Zhou_Simultaneous_Localization_and_2014_CVPR_paper.pdf)
- Already covered, pointers only:
  - VINS-Mono's 4-DoF pose graph as a reduced drift parametrisation, and LDSO's Sim(3) loop correction (old D §3).
  - LoopSplat's "close loops only at the end" variant: TUM mean 12.54 vs 3.33 cm (old C §2).
  - Classical triangulation + BA from an accurate ARKit prior makes it worse in all 15 ScanNet++ scenes (0.55° → 0.74°), from the earlier report.

### Inferences
- **The project's pipeline has no published counterpart with numbers.** It corrects given poses offline with SIFT + depth loop edges and a low-dimensional drift model, then trains splatfacto with frozen cameras. Kyriazis is the closest analogue (sparse refinement of an external VIO prior, no depth, no drift model). It removes about a third of translation drift on the one drifted chunk, against the project's 86–87 % of heading drift [PROJECT DATA]. The gap is plausibly explained by (a) the project's drift lying exactly inside its 3-parameter model, and (b) depth making the loop edges metric, where Kyriazis relies on epipolar residuals that barely see along-track drift.
- **Three of Kyriazis's observations reproduce the project's own findings** (from the earlier reports):
  1. A rigid offset carried by the prior is never removed by a solver anchored to that prior; this is the "mean anchor" of the per-camera prior.
  2. Correcting an input that is already at the floor costs accuracy (project: Clean −0.29 / −0.77 dB before the dead zone).
  3. The metric anchor (absolute scale) is not recoverable by refinement.

  The project's dead zone and its "return the input unchanged" branch are the design answer to the second point. Kyriazis reaches the same conclusion in words: the prior's weight "belongs with an assessment of prior quality".
- **Basso et al. and SLAC show the other side of drift correction:** part of what looks like trajectory drift in RGB-D odometry is depth calibration error. Pre-correcting the sensor removes 29–53 % of whole-path drift without any loop closure, so a drift model fitted to real RGB-D odometry would partly be fitting sensor error.

### Gaps
- No NeRF/3DGS or pose-graph study was found that injects heading, scale or translation-random-walk drift into an otherwise accurate RGB-D trajectory and reports trajectory and rendering error before and after correction.
- No pre-correction study on real **RGB-D** (non-VIO) input with rendering numbers was found. Kyriazis's downstream splatting control was not extracted in detail here.
- Kyriazis 2026 is a single-author preprint and postdates my training data; its LaMAR numbers could not be cross-checked.

---

## 4. Scale with RGB-D: depth-scale bias of Kinect v1 / Asus Xtion, TUM's calibration notes, and whether loop closure can fix a global scale error

### Takeaway
Documented systematic depth errors of PrimeSense sensors (Kinect v1, Xtion) are of order **0.25–1.5 % at 1–2 m**: +5 to −15 mm at 1 m and +5 to −25 mm at 2 m across two Kinects and an Xtion. Warping grows beyond about 3 m and differs from unit to unit, and an uncalibrated cloud's "average depth … is not generally correct". TUM pre-scaled fr1 depth by 1.035 and fr2 by 1.031 (fr3, recorded with an Xtion, by 1.000), and ORB-SLAM2 still found 4 % on fr2 (old D §4). The project's 1.5 % (fr1) and 0.4 % (fr3) disagreement between image + depth geometry and motion capture [PROJECT DATA] is therefore inside the documented range. **Loop closure cannot remove a uniform depth-scale bias.** Scaling every depth by s scales all points and all relative translations by s without changing a single pixel projection, so every loop still closes. A Sim(3) graph corrects only scale *drift* relative to the anchor frame (Strasdat), and only an external metric reference fixes absolute scale: RTAB-Map scales to ground truth, Quenzel rescales to the mean depth ratio, and in Kyriazis "no arm recovers the metric anchor". Non-uniform, range- or pixel-dependent distortion is different: it does make loops inconsistent, which is what SLAC, CLAMS and BAD SLAM self-calibrate, but each of them still takes the overall scale from something it trusts.

### Cited Findings

**Magnitude of Kinect v1 / Xtion depth error**
- **Gonzalez-Jorge et al. 2013** (two Kinects, one Xtion; abstract only) [PR, Measurement] — [Gonzalez-Jorge et al. 2013 record](https://dissem.in/p/23048401/metrological-evaluation-of-microsoft-kinect-and-asus-xtion-sensors)
  - Accuracy "change[s] from 5mm to −15mm for 1m range and from 5mm to −25mm for 2m range".
  - Precision is 1–6 mm at 1 m and 4–14 mm at 2 m, degrading as a second-order polynomial, with no measurements beyond 7 m.
  - No dependence on sensor type or on the incidence angle (45°, 90°, 135°). A later secondary source quotes "≤ 12 mm up to 2 m" instead of 14 mm.
- **Khoshelham & Elberink 2012** (Kinect) [PR, Sensors] — [Khoshelham & Elberink 2012](https://www.mdpi.com/1424-8220/12/2/1437)
  - The random error "increases quadratically with increasing distance from the sensor and reaches 4 cm at the maximum range of 5 meters"; point spacing in depth is "as large as 7 cm" at 5 m.
  - Against a FARO laser scan, "about 84% of the point pairs are less than 3 cm apart", and after calibration "the mean and median discrepancies are close to zero … no systematic shifts"; with an uncalibrated Kinect "the discrepancies are clearly larger".
  - Systematic errors from "inadequate calibration … can be eliminated by a proper calibration".
- **Herrera, Kannala, Heikkilä 2012** [PR, TPAMI] — [Herrera et al. 2012](https://users.aalto.fi/~kannalj1/publications/tpami2012.pdf)
  - The manufacturer's calibration does not correct depth distortion; "At 1m distance the manufacturer calibration has twice the uncertainty", and after 1.5 m both calibrations perform similarly.
  - Using "the calibration of another Kinect is highly inaccurate", i.e. units differ.
- **Teichman, Miller, Thrun 2013 (CLAMS)** [PR, RSS 2013] — [CLAMS](https://www.roboticsproceedings.org/rss09/p27.pdf)
  - Kinect / Xtion depth "tends to be accurate out to about three meters"; beyond that, "systematic warping … substantially degrades accuracy with increasing distance", and it "varies from one sensor to the next".
  - The learned depth-multiplier images are displayed on a 0.9–1.1 colour scale.
  - The method needs a trusted subset: maps built only from points "observed from less than two meters".
  - An error in focal length is "linearly myopic": absolute error grows linearly with distance.
- **Zhou & Koltun 2014 (SLAC)** [PR, CVPR 2014] — [SLAC](https://openaccess.thecvf.com/content_cvpr_2014/papers/Zhou_Simultaneous_Localization_and_2014_CVPR_paper.pdf)
  - Distortion is low-frequency and is modelled as a displacement field over the measuring volume. In Fig. 2(a), the depth component on the 1.5 m slice spans a 1.48–1.52 m colour scale; this is my reading of the colour bar, i.e. about ±1.3 %.
  - "real-world camera distortion is sufficiently strong to corrupt reconstruction results even with perfect localization".
- **Basso, Menegatti, Pretto 2018** (two Kinect 1, one Xtion, one Kinect 2) [PR, T-RO] — [Basso et al. 2018](https://arxiv.org/abs/1701.05748)
  - Structured-light sensors show, besides a local distortion, a "global error": "The average depth of each point cloud is not generally correct and, in the case of SL sensors, sometimes even the average orientation is wrong."
  - The plane-fit RMS error is super-linear in depth for all sensors; the ToF local distortion is "typically less than 1 cm".

**TUM's own calibration (pointers to old D §4, plus one new fact)**
- New: TUM's page describes fr3/long_office_household as "The Asus Xtion sensor was moved along a large round through a household and office scene … The end of the trajectory overlaps with the beginning so that there is a large loop closure." — [TUM download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
- Old D §4: depth correction factors 1.035 (fr1), 1.031 (fr2), 1.000 (fr3), already applied to the files; measured against checkerboard depth from the *calibrated RGB camera*. Two different Kinects were used for fr1 and fr2. TUM recommends ROS-default intrinsics without undistortion for the pre-registered depth. TUM's ATE uses rigid Horn alignment, without scale. ORB-SLAM2: fr2 depth "4% scale bias", config `DepthMapFactor 5208`. — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf); [TUM file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats); [ORB-SLAM2](https://arxiv.org/abs/1610.06475)

**How systems and evaluations deal with scale**
- RTAB-Map presents TUM results "with the map scaled to minimize the error against the ground truth", because "depth image values from some TUM RGB-D sequences can be slightly off, causing also a scale problem" (old C §1). — [RTAB-Map](https://arxiv.org/abs/2403.06341)
- Quenzel et al. run a visual-only global BA and then "rescale the whole map s.t. the mean ratio of the triangulated and the corresponding measured distance are equal to one", i.e. they adopt the depth's average scale (old D §3). — [Quenzel et al. 2017](https://www.ais.uni-bonn.de/papers/IROS_2017_Quenzel.pdf)
- The RGB-D 3DGS / neural SLAM evaluation code checked in §1 (MonoGS, LoopSplat, SplaTAM, Point-SLAM, Loopy-SLAM, Gaussian-SLAM) aligns RGB-D trajectories rigidly, without scale. A depth-scale bias therefore shows up in their published ATE rather than being hidden. — code links in §1
- Strasdat 2010: an SE(3) graph "would not deal with scale drift"; Sim(3) corrects it, but with the first pose fixed "there is still a scale ambiguity". — [Strasdat et al. 2010](https://www.roboticsproceedings.org/rss06/p10.pdf)
- Kyriazis 2026: "no arm recovers the metric anchor itself, which is localization rather than refinement"; "Sim(3) alignment … forgives exactly the gauge and scale that a metric AR prior exists" to provide. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- Zhang & Scaramuzza 2018: when scale is observable (stereo, inertial), evaluation aligns with a rigid-body or yaw-only transform, never a similarity, so a scale error is counted as error. — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)

### Inferences
- **Why loop closure cannot see a uniform depth bias.**
  - Mechanism: with fixed RGB intrinsics, a point's pixel location depends only on X/Z and Y/Z. Multiplying every depth by s multiplies every back-projected point and every frame-to-frame translation by s; rotations and all reprojections are unchanged.
  - Consequence: every relative-pose edge, odometry or loop, is scaled consistently, and every loop closes with zero residual. Neither an SE(3) nor a Sim(3) pose graph has any signal to act on.
  - What can fix it: an external metric reference (motion capture, an IMU's accelerometer, a known-length object, a calibration target). Literature practice matches this: RTAB-Map's ground-truth scale fit, ORB-SLAM2's hand-tuned fr2 factor, TUM's checkerboard factor.
  - Non-uniform distortion (range-dependent, radial) does break loop consistency, which SLAC and CLAMS exploit, but they too fix the overall scale by trusting a subset: near range, the average depth, or a checkerboard.
- **Consequence for the project's scale-drift condition [PROJECT DATA].**
  - WP2's scale drift is a uniform scaling about frame 0. This has exactly the form of a depth-scale bias (old D §3), and SIFT + depth loop edges carry the depth's scale.
  - The best any depth-referenced correction can do is return the trajectory to the *depth's* scale. On fr1 that is about 1.5 % from motion capture, against 1.62 % injected, so the floor (≈ 1.5 % of the distance to frame 0, i.e. ≈ 2.1 cm by proportion to the 2.25 cm drift error) leaves almost nothing to gain. On fr3 (0.4 % vs 1.15 %) roughly two-thirds is recoverable in principle.
  - "Cannot fix scale drift on fr1" is therefore what the sensor literature predicts, not a failure of the method.
- **The project's 1.5 % on fr1 is plausible.** It lies within the per-unit spread Gonzalez-Jorge reports (up to −1.5 % at 1 m, −1.25 % at 2 m), within SLAC's ±1.3 % field, and below TUM's own 3.1–3.5 % pre-scaling and ORB-SLAM2's 4 % residual on fr2. TUM's factor was measured against the RGB camera's checkerboard, so any RGB focal-length error enters the depth scale one-to-one (old D §4). fr3's smaller 0.4 % is consistent with fr3 being an undistorted Xtion sequence with ds = 1.000.
- **Cm-level TUM rankings partly reflect scale handling.** Under SE(3)-aligned ATE, a 1.5 % scale error over fr1/desk's 2.4 × 1.3 m extent contributes on the order of 1 cm. That is comparable to the spread among top RGB-D systems (1.5–2.6 cm).

### Gaps
- No published measurement was found of the residual depth-vs-motion-capture scale of TUM fr1 (or fr3) after TUM's pre-scaling (old D gap stands).
- Gonzalez-Jorge's numbers come from the abstract only, and the secondary source disagrees on the 2 m precision (12 vs 14 mm). The SLAC ±1.3 % comes from reading a figure colour bar.
- No paper was found that experimentally demonstrates, on RGB-D data, that loop closure leaves a uniform depth-scale bias untouched. The statement rests on the observability argument (Strasdat, Zhang & Scaramuzza, Kyriazis) and on practice (RTAB-Map, ORB-SLAM2, Quenzel).
- Smisek et al. 2011 ("3D with Kinect") was downloaded but its depth-correction results were not extracted.
