# Loop-closure detection and geometric verification for short indoor RGB-D sequences (TUM fr1/desk, fr3/long_office_household)

Notes compiled 2026-12-20. Conventions used below:

- **[PR]** = peer-reviewed paper, **[pre]** = preprint, **[code]** = official source code / docs, **[own]** = my own measurement made in this session (not from literature; details in the Inferences blocks).
- "fr3/office" in the papers = `freiburg3_long_office_household`.
- Numbers copied from PDF tables were extracted with `pdftotext` and cross-checked between papers where possible; where a table row was ambiguous in the extraction I say so.
- Publication status of the main sources: ORB-SLAM2 (IEEE T-RO 2017), DBoW2 (IEEE T-RO 2012), BundleFusion (ACM ToG 2017), ElasticFusion (RSS 2015), DVO-SLAM (IROS 2013), RGB-D SLAM v2 (IEEE T-RO 2014; the PDF header reads "January 2012"), BAD SLAM (CVPR 2019), Choi et al. (CVPR 2015) and AnyLoc (IEEE RA-L 2023) are peer-reviewed. The RTAB-Map paper was read as its arXiv copy (2403.06341); a search result identifies it as the Journal of Field Robotics 2019 article (vol. 36, no. 2, pp. 416–446), but the arXiv page I read did not state the venue. arXiv 2601.02723, 1910.04755 and 2508.13488 are preprints.
- Not everything in the brief could be covered: the session hit a rate limit, and several pages (Open3D docs site, CVF open-access HTML) were unreachable. Uncovered items are listed under "Gaps" rather than filled from memory.

---

## 1. Candidate selection: which non-consecutive pairs to try

### Takeaway
For ~200 frames, candidate selection is not needed for speed: matching every pair on the CPU costs about 20–25 s per sequence (own measurement), so the published candidate-selection machinery (bag of words, ferns, metric neighbourhood search) matters here only as a way to reduce false positives, not as a way to save time. Published systems split into three families: appearance retrieval (DBoW2 in ORB-SLAM2/BAD SLAM, ferns in ElasticFusion, incremental BoW + Bayes filter in RTAB-Map), brute-force matching of everything (BundleFusion, Choi et al., COLMAP exhaustive) and pose/graph-neighbourhood search (DVO-SLAM, RGB-D SLAM v2, RTAB-Map proximity).

### Cited Findings

**Brute force (all pairs)**
- BundleFusion matches each new frame's SIFT features "to the features of all previously seen frames", then filters; GPU timings are 4–5 ms per frame for SIFT and ≈0.05 ms per frame pair for matching. — [Dai et al. 2017, ACM ToG, PR](https://arxiv.org/abs/1604.01093)
- BundleFusion's hierarchy: chunks of 11 consecutive frames (adjacent chunks overlap by 1 frame), all pairs inside a chunk are matched; the first frame of each chunk becomes a keyframe that is matched against all previous keyframes. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- COLMAP recommends exhaustive matching when "the number of images in your dataset is relatively low (up to several hundreds)"; it scales quadratically. — [COLMAP tutorial, code/docs](https://colmap.github.io/tutorial.html)
- Choi, Zhou & Koltun register every pair of 50-frame fragments geometrically ("we test each pair of fragments to find overlapping pairs") and leave outlier rejection to the back end. — [Choi et al., CVPR 2015, PR](https://www.cv-foundation.org/openaccess/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- Choi et al. also ran an image-based alternative with "loop closure detection … performed between every single pair of frames" using the DVO-SLAM loop test. — [Choi et al. 2015](https://www.cv-foundation.org/openaccess/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- RGB-D SLAM v2 states the opposite for online use: "a comparison of a new frame to all predecessor frames is not feasible" (2012–2014 hardware, online operation). — [Endres et al., IEEE T-RO 30(1) 2014, PR](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)

**Sequential + retrieval (COLMAP)**
- COLMAP sequential matching defaults: `overlap = 10`, `quadratic_overlap = true`, `loop_detection = false`; when enabled, `loop_detection_period = 10`, `loop_detection_num_images = 50`, `loop_detection_num_nearest_neighbors = 1`, `loop_detection_num_checks = 256`. Vocabulary-tree matching defaults: `num_images = 100`, `num_nearest_neighbors = 5`. Exhaustive `block_size = 50`. (Values from tag 3.11.1.) — [COLMAP pairing.h, code](https://raw.githubusercontent.com/colmap/colmap/3.11.1/src/colmap/feature/pairing.h)
- COLMAP has a `loop_detection_min_index_distance` option: retrieved images must be at least that far apart in the sequence (0 disables). Loop detection needs a pre-trained vocabulary tree. Vocabulary-tree matching is "the recommended matching mode for large image collections (several thousands)". — [COLMAP tutorial](https://colmap.github.io/tutorial.html)

**Bag of words (DBoW2, ORB-SLAM2, BAD SLAM)**
- DBoW2: FAST+BRIEF bag of words with a vocabulary tree; "The whole technique, including feature extraction, requires 22ms per frame in a sequence with 26300 images". FAST+BRIEF takes 13 ms per image versus 100–400 ms for SURF; the paper quotes 100–700 ms for SIFT/SURF in earlier loop-closing work. — [Gálvez-López & Tardós, IEEE T-RO 2012, PR](http://doriangalvez.com/papers/GalvezTRO12.pdf)
- DBoW2 groups database images that are close in time into "islands" so that they do not compete, and requires the match to be consistent with k previous queries; k = 3 was chosen, with normalised similarity threshold α = 0.3 in the reported runs. — [Gálvez-López & Tardós 2012](http://doriangalvez.com/papers/GalvezTRO12.pdf)
- ORB-SLAM2 uses "a Place Recognition module based on DBoW2" for relocalisation and loop detection. — [Mur-Artal & Tardós, IEEE T-RO 2017, PR](https://arxiv.org/abs/1610.06475)
- ORB-SLAM2 candidate query (code): keyframes connected to the query in the covisibility graph are excluded; candidates must share more than 0.8 × the maximum number of common words; their BoW score must be ≥ `minScore`; scores are accumulated over each candidate's 10 best covisible neighbours and only groups above 0.75 × the best accumulated score are kept. — [ORB_SLAM2 KeyFrameDatabase.cc, code](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/src/KeyFrameDatabase.cc)
- ORB-SLAM2 `minScore` is the lowest BoW score between the current keyframe and its own covisible neighbours (so the threshold adapts to the scene); no loop is attempted if fewer than 10 keyframes have passed since the last loop (`mpCurrentKF->mnId<mLastLoopKFid+10`); a candidate must be detected consistently in `mnCovisibilityConsistencyTh = 3` consecutive keyframes. — [ORB_SLAM2 LoopClosing.cc, code](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/src/LoopClosing.cc)
- BAD SLAM takes every 10th frame as a keyframe and uses "a standard bag-of-words approach based on binary features to identify the keyframe m most similar to the latest keyframe k". — [Schöps, Sattler & Pollefeys, CVPR 2019, PR](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- The BAD SLAM code uses DLib/DLoopDetector with the BRIEF vocabulary `brief_k10L6.voc`, plus OpenGV and g2o at loop closures; it requires CUDA. — [ETH3D/badslam README, code](https://github.com/ETH3D/badslam)

**RTAB-Map**
- RTAB-Map quantises features into an incremental vocabulary (no pre-training), scores the new node against all nodes in working memory with TF-IDF and a Bayes filter, and accepts a hypothesis above `Rtabmap/LoopThr` (default 0.11). Only `Kp/MaxFeatures` = 500 features are quantised. — [Labbé & Michaud, arXiv copy of the RTAB-Map journal paper](https://arxiv.org/abs/2403.06341)
- The most recent nodes sit in short-term memory and are not used for loop detection, which prevents matching against just-visited places. The paper gives `Mem/STMSize` = 30; the current source header gives 10. — [Labbé & Michaud](https://arxiv.org/abs/2403.06341); differs from [rtabmap Parameters.h, code](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h)
- RTAB-Map proximity detection defaults: `RGBD/ProximityBySpace` = true ("locations in Working Memory near in space"), `RGBD/ProximityByTime` = false, `RGBD/ProximityMaxGraphDepth` = 50, `RGBD/ProximityAngle` = 45°, `RGBD/LocalRadius` = 10 m. The paper describes proximity detection as using laser scans when available. — [rtabmap Parameters.h](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h); [Labbé & Michaud](https://arxiv.org/abs/2403.06341)

**Pose / graph-neighbourhood search**
- DVO-SLAM: "we chose a metrical nearest neighbour search, because we operate in space restricted indoor environments and our visual odometry is sufficiently accurate. We search loop closure candidates in a sphere with predefined radius around the keyframe position." At the end of a dataset it searches additional loop constraints for every keyframe and optimises again. — [Kerl, Sturm & Cremers, IROS 2013, PR](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- RGB-D SLAM v2 uses three candidate types: n immediate predecessors; k frames drawn at random from the geodesic (graph) neighbourhood of the previous frame, i.e. a limited-depth minimum spanning tree, biased towards earlier frames; and l frames sampled at random from the keyframes. A frame becomes a keyframe when it cannot be matched to the previous keyframe. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- RGB-D SLAM v2 parameters reported for fr1/desk and fr1/room: 2/2/5 (n/l/k); fr2/desk 4/4/10; long sequences 8/8/20. "For short, feature-rich sequences low values can be set, as done for 'fr1/desk'." Using the geodesic neighbourhood reduced the average error by 26 % on the "Robot SLAM" sequences at equal candidate count. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- Open3D's reconstruction system builds, inside each 100-frame fragment, odometry edges for consecutive frames and loop edges for every pair of keyframes (`n_keyframes_per_n_frame = 5`), i.e. all keyframe pairs in the fragment are tried. — [Open3D make_fragments.py, code](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/make_fragments.py); [initialize_config.py, code](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/initialize_config.py)

**Ferns (ElasticFusion)**
- ElasticFusion adds predicted model views to a randomised fern encoding database (Glocker et al.) and each frame looks for a matching view; this is used only for "global" loops. "Local" loops need no retrieval: each frame the active (recently seen) part of the model is registered against the inactive part from the current pose estimate. — [Whelan et al., RSS 2015, PR](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf)

**Learned global descriptors**
- AnyLoc aggregates features from off-the-shelf self-supervised models "without any re-training or fine-tuning" and reports up to 4× higher performance than existing VPR approaches across indoor, outdoor, aerial, underwater and subterranean data. — [Keetha et al., IEEE RA-L 2023, PR](https://arxiv.org/abs/2308.00688)
- A January 2026 preprint replaces DPV-SLAM's bag-of-visual-words loop detection with AnyLoc and reports better loop-closure accuracy indoors and outdoors (short paper; I only saw the search summary, not the full text). — [arXiv 2601.02723, pre](https://arxiv.org/abs/2601.02723v1)

### Inferences
- **[own] Timing on this machine** (Intel Core Ultra 9 275HX, OpenCV 5.0.0, 24 threads reported by `cv2.getNumThreads()`, training frames only, 640×480, SIFT capped at 1000 features per frame, script `F:\Temp\claude\s\174793706671\scratchpad\tools\bench_loops.py`):

  | Step | fr1/desk (215 frames) | fr3/long_office (186 frames) |
  |---|---|---|
  | SIFT detect + describe | 35.5 ms/frame | 35.1 ms/frame |
  | ORB (1000 features) detect + describe | 6.0 ms/frame | 12.5 ms/frame |
  | SIFT brute-force 2-NN + ratio test 0.75 | 0.83 ms/pair | 1.39 ms/pair |
  | ORB brute-force 2-NN (Hamming), 300 sampled pairs | 0.76 ms/pair | 0.71 ms/pair |
  | Number of unordered pairs | 23,005 | 17,205 |
  | All-pairs SIFT matching, total (pairs × ms/pair) | ≈ 19 s | ≈ 24 s |
  | 3-point RANSAC + Kabsch, 300 iterations, plain Python loop | 23.3 ms/pair on 14,295 pairs | 25.2 ms/pair on 12,124 pairs |
  | Whole all-pairs run, wall clock | 353 s | 331 s |

  So matching all pairs is cheap; my unoptimised Python RANSAC is what made the run take 5–6 minutes. It was run on every pair with at least 12 depth-valid ratio matches; restricting it to pairs with more matches, vectorising the hypotheses, or using a compiled estimator would bring the total well inside "a few minutes". Feature extraction is already paid for by the existing step.
- Because all pairs are affordable, the role of a "temporal gap threshold" changes. In ORB-SLAM2, RTAB-Map and COLMAP the gap / covisibility exclusion exists so that retrieval does not return the neighbours of the query. In an all-pairs scheme there is nothing to exclude: every verified pair is just an edge, as in BundleFusion. A gap is only needed to decide which edges get the more suspicious treatment (robust kernel, pruning).
- Pose-based preselection (frustum overlap from the input poses) is unnecessary for speed. If used, it should be a generous pre-filter and never a verification gate, because the input poses are the thing being corrected. Scale of the problem, from the drift levels in the brief and the TUM path lengths (9.263 m, 21.455 m): scale drift 1.15–1.62 % of path gives about 0.11–0.15 m at the end of fr1/desk and 0.25–0.35 m at the end of fr3; yaw drift 0.098–0.165 °/m gives about 0.9–1.5° (fr1) and 2.1–3.5° (fr3). These are small against the 0.2–1.4 m relative translations of the verified far-apart pairs I measured, so a pose-based pre-filter would still find the right pairs, but it buys nothing here.
- Learned global descriptors (AnyLoc and similar) solve a retrieval problem this setting does not have. They would add a model dependency and CPU inference cost to replace a 20-second exhaustive match.

### Gaps
- NetVLAD, SALAD, BoQ, MixVPR and EigenPlaces were not researched (rate limit); I have no cited numbers for them, nor CPU inference times for AnyLoc. The AnyLoc backbone size was only mentioned in a search summary, so I do not state it.
- I did not find a published CPU timing for OpenCV SIFT/ORB + brute-force matching at 640×480 on current hardware; the table above is my own measurement and depends on the feature cap (1000) and on the machine.
- The exact rule by which DBoW2/DLoopDetector excludes recently added images was not extracted (only the "islands" grouping was).
- BundleFusion's "frustum overlap" style pose-based search: the paper text I read describes feature matching against all previous frames/keyframes, not a pose-based candidate filter. I found no pose-based candidate selection in it.

---

## 2. Geometric verification with depth

### Takeaway
Published RGB-D front ends accept a loop on roughly 20–40 geometrically consistent feature matches (ORB-SLAM2: ≥20 RANSAC inliers then ≥40 after guided search; RTAB-Map: ≥20 PnP inliers), or on far fewer matches when additional dense checks are stacked on top (BundleFusion: ≥5 matches but max residual 2 cm, a spanned-area test and a dense depth/normal/colour re-projection test). Edge weighting is mostly crude: identity information in ORB-SLAM2, covariance from the alignment Hessian in DVO-SLAM, correspondence-count-based information in Open3D; I found no source that quantifies how relative-pose accuracy degrades with viewpoint change.

### Cited Findings

**ORB-SLAM2 (RGB-D)**
- With stereo or depth, scale is observable, so loop validation and pose-graph optimisation "are based on rigid body transformations instead of similarities". — [Mur-Artal & Tardós 2017](https://arxiv.org/abs/1610.06475)
- Code path: ORB matches via BoW with ratio 0.75; candidates with < 20 matches are discarded; RANSAC solver `SetRansacParameters(0.99,20,300)` (probability 0.99, min 20 inliers, max 300 iterations) with fixed scale; guided search (`SearchBySim3`, window 7.5); non-linear refinement with threshold 10 and requirement `nInliers>=20`; projection of the loop keyframe's neighbourhood map points (window 10); final acceptance if `nTotalMatches>=40`. — [ORB_SLAM2 LoopClosing.cc](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/src/LoopClosing.cc)
- Essential-graph optimisation uses the identity as information matrix for every edge (`matLambda = Identity`), includes covisibility edges with at least `minFeat = 100` shared points plus spanning-tree and loop edges, runs 20 iterations, and sets no robust kernel. — [ORB_SLAM2 Optimizer.cc, code](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/src/Optimizer.cc)
- After the pose graph, ORB-SLAM2 runs a full bundle adjustment in a separate thread "to achieve the optimal solution". — [Mur-Artal & Tardós 2017](https://arxiv.org/abs/1610.06475)

**RTAB-Map**
- The loop transform is computed with the same motion estimation as visual odometry (PnP RANSAC via OpenCV) and accepted only with at least `Vis/MinInliers` (default 20) inliers; if a scan or point cloud is available, ICP refines the link. — [Labbé & Michaud](https://arxiv.org/abs/2403.06341)
- Defaults in the current source: `Vis/EstimationType` = 1 (0: 3D→3D, 1: 3D→2D PnP, 2: 2D→2D), `Vis/PnPReprojError` = 2 px, `Vis/InlierDistance` = 0.1 m (3D→3D mode), `Vis/Iterations` = 300, `Vis/RefineIterations` = 5, `Vis/CorNNDR` = 0.8, `Vis/MaxFeatures` = 1000, `Vis/MinInliersDistribution` = 0 (PCA spread check, off), `Vis/MeanInliersDistance` = 0 (off). ICP: `Icp/CorrespondenceRatio` = 0.1, `Icp/MaxCorrespondenceDistance` = 0.05 (0.1 with libpointmatcher), `Icp/MaxTranslation` = 0.2 m, `Icp/MaxRotation` = 0.78 rad, `Icp/Iterations` = 30, `Icp/VoxelSize` = 0.05. `VhEp/Enabled` = false (optional fundamental-matrix check, `VhEp/MatchCountMin` = 8). — [rtabmap Parameters.h](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h)
- Odometry covariance is computed with the median absolute deviation over the 3D correspondences. `RGBD/LoopCovLimited` (default false) limits the covariance of non-neighbour links to the minimum covariance of neighbour links. — [Labbé & Michaud](https://arxiv.org/abs/2403.06341); [rtabmap Parameters.h](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h)

**BundleFusion**
- Key Point Correspondence Filter: correspondences are added greedily in order of match distance, the rigid transform is fitted with Kabsch; the set is rejected or thinned if the maximum residual exceeds 0.02 m or if any condition number of the point covariances / cross-covariance exceeds 100 (points on a line or rotationally symmetric). — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- Surface Area Filter: the 3D keypoints of each frame are projected onto their two principal axes; if the oriented 2D bounding box is below 0.032 m² the match set is discarded. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- Dense Verification on 80×60 downsampled frames, both directions: a pixel correspondence is valid if depth discrepancy < 0.15 m, normal dot product > 0.9 and intensity difference < 0.1; the pair is rejected if the re-projection error exceeds 0.075 m or fewer than 2 % of pixels (0.02·w·h) are valid. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- Minimum number of correspondences N_min = 5 ("N_min = 3 is sufficient to define a valid frame-to-frame transform; however, we found N_min = 5 to be a good compromise between precision and recall"). — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- For Kinect data BundleFusion loosens the thresholds: dense re-projection threshold 0.3 m and residual pruning at 0.16 m (defaults, for the Structure Sensor: 0.075 m and 0.05 m). — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- BundleFusion has no relative-pose edges: the surviving 3D point correspondences enter the global optimisation directly as sparse residuals, together with a dense photometric/geometric term whose weight is increased linearly. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)

**DVO-SLAM**
- Entropy ratio test: α = H(ξ_{k:k+j}) / H(ξ_{k:k+1}), the entropy (∝ log-determinant of the covariance) of the estimate to the current frame divided by that of the keyframe's very first frame; a new keyframe is taken when α falls below a threshold. For loops the denominator is the average entropy of all successful matches of intermediate frames to the keyframe; the test is applied at coarse resolution, then again after refinement at higher resolution, and only then is an edge inserted. — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- "Every edge is weighted with the covariance matrix Σ of the relative motion estimate", so uncertain edges absorb more of the correction; optimisation with g2o. — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- Fig. 3 of that paper registers frame 50 of fr1/desk against all other frames: "a high entropy ratio coincides with a low error in the estimate", and the ratio rises again when the camera returns (frames 420–450). — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)

**RGB-D SLAM v2**
- Three-point RANSAC on 3D feature correspondences, inliers by a Mahalanobis-distance threshold, recursive re-estimation with a shrinking threshold, a minimum number of matching features, and features without depth included in the verification. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- Refining the two-frame estimate by minimising squared Mahalanobis distance ("two-frame sparse bundle adjustment") "shows only a slight improvement of the overall trajectory estimates"; adding landmarks to the global graph gave "only minor improvements" at much higher runtime. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- Environment Measurement Model (EMM): after aligning two frames, depth points of one are projected into the other and counted as inliers (within 3σ), outliers (in observed free space) or occluded; quality q = I / (I + O), and a transformation is rejected below a threshold on q; inliers must also be at least 25 % of the observed points (this sentence was partly garbled in my text extraction). Runtime 0.82 ms per bidirectional evaluation. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- On the fr1 sequences a q threshold between 0.25 and 0.9 gave only "a minor improvement over the baseline"; above 0.95 robustness decreased. On the "Robot SLAM" sequences the EMM greatly reduced the error (thresholds up to 0.9). — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- "The individual estimations are noisy, particularly in situations with few features or when most features are far away, or even out of range." — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)

**ElasticFusion**
- Local loop: the active and inactive model renderings are registered with the same photometric + geometric tracker; the result is accepted if the residual is "sufficiently small", the number of inlier measurements is above a minimum, and all eigenvalues of the pose covariance (inverse Gauss-Newton Hessian) are below a threshold. The paper gives no numeric values. — [Whelan et al. 2015](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf)
- Global loop: the fern match is registered the same way, then the deformation is tested for consistency with the model geometry; it is rejected if the constraint cost is already small (it should be a local loop) or if the optimised deformation cost stays large. "We are less likely to accept unreliable fern matching triggered deformations as they operate on a much coarser scale than the local loop closure matches." — [Whelan et al. 2015](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf)

**BAD SLAM**
- Initial relative pose from the keypoint matches, refined by direct alignment; the latest keyframe k is also aligned to the neighbours m−1 and m+1 of the retrieved keyframe m, and the loop is accepted only if the three estimates agree within translation and angle thresholds; the averaged relative pose goes into a pose-graph step, followed by direct bundle adjustment. — [Schöps et al. 2019](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- "The convergence region [of direct alignment] is small." — [Schöps et al. 2019](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)

**Open3D**
- Multiway registration tutorial: edges between neighbouring nodes are odometry edges (`uncertain=False`), all other pairs are loop-closure edges (`uncertain=True`); transforms from coarse-then-fine point-to-plane ICP; information matrix from `get_information_matrix_from_point_clouds(source, target, max_correspondence_distance_fine, transformation)`, so that the edge loss "approximates the RMSE of the corresponding sets between the two nodes". — [Open3D multiway_registration notebook, code/docs](https://raw.githubusercontent.com/isl-org/Open3D/main/docs/jupyter/pipelines/multiway_registration.ipynb)
- Reconstruction system: a non-consecutive keyframe pair is initialised by a feature-based estimate (`pose_estimation` from `opencv_pose_estimation`, flag `success_5pt`), then refined by `compute_rgbd_odometry` with `depth_diff_max = 0.07`; the edge is added only if that succeeds, with the information matrix returned by the odometry. Consecutive pairs start from identity and are always added. `depth_max = 3.0`, `depth_min = 0.3`. — [make_fragments.py](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/make_fragments.py); [initialize_config.py](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/initialize_config.py)

**COLMAP (2D-only reference point)**
- Two-view geometry defaults: `min_num_inliers = 15`, RANSAC `max_error = 4.0` px, `confidence = 0.999`, `min_inlier_ratio = 0.25`, `max_num_trials = 10000`. — [COLMAP two_view_geometry.h, code](https://raw.githubusercontent.com/colmap/colmap/main/src/colmap/estimators/two_view_geometry.h)

**DBoW2 (2D-only reference point)**
- Geometric check: a fundamental matrix found by RANSAC "supported by at least 12 correspondences". — [Gálvez-López & Tardós 2012](http://doriangalvez.com/papers/GalvezTRO12.pdf)

### Inferences
- **[own] What a plain 3D-3D check finds on the two sequences** (SIFT ≤1000 features/frame, ratio 0.75, nearest-pixel depth in 0.3–4.0 m, 3-point RANSAC + Kabsch, 5 cm inlier threshold, 300 iterations; training frames only; **ground truth was not read, so "verified" means "passed this test", not "confirmed correct"**):

  | Frame gap | fr1/desk: pairs / with ≥30 inliers / median inlier ratio / median rel. motion | fr3: pairs / with ≥30 inliers / median inlier ratio / median rel. motion |
  |---|---|---|
  | 1 | 214 / 209 / 0.92 / 0.04 m, 2.3° | 185 / 183 / 0.86 / 0.10 m, 4.1° |
  | 2–3 | 425 / 407 / 0.89 / 0.10 m, 5.4° | 367 / 336 / 0.82 / 0.29 m, 9.9° |
  | 4–10 | 1456 / 946 / 0.85 / 0.23 m, 12.5° | 1253 / 507 / 0.74 / 0.57 m, 16.9° |
  | 11–20 | 1995 / 415 / 0.83 / 0.28 m, 23.2° | 1705 / 203 / 0.75 / 0.92 m, 14.4° |
  | 21–40 | 3690 / 186 / 0.80 / 0.24 m, 25.4° | 3110 / 143 / 0.83 / 0.56 m, 16.8° |
  | 41–80 | 6180 / 571 / 0.81 / 0.46 m, 20.7° | 5020 / 10 / 0.69 / 0.95 m, 19.5° |
  | 81–120 | 4580 / 238 / 0.79 / 0.36 m, 20.8° | 3420 / 0 / – / – |
  | 121–160 | 2980 / 419 / 0.81 / 0.37 m, 15.5° | 1820 / 409 / 0.75 / 0.90 m, 14.8° |
  | >160 | 1485 / 502 / 0.87 / 0.36 m, 16.9° | 325 / 230 / 0.81 / 0.83 m, 20.4° |

  The inlier ratio (inliers / depth-valid ratio matches) of accepted far-apart pairs is about as high as for near pairs (0.7–0.9), and the relative motions bridged are typically 0.2–1.4 m and 9–27°. The pairs that pass are those with moderate viewpoint change; wide-baseline revisits are simply not matched by SIFT. This test says nothing about how accurate those relative poses are.
- A threshold of roughly 20–30 inliers is consistent across the literature (ORB-SLAM2 20 then 40, RTAB-Map 20) and with my fr3 run, where the gap band 60–120 (no revisit expected in a single large loop) contained 148 accepted pairs at ≥10 inliers, 15 at ≥15, 1 at ≥20 and 0 at ≥30. I treat the low-inlier acceptances in that band as suspect, but without ground truth I cannot say they are false.
- BundleFusion's very low N_min = 5 is only usable because of the three extra tests. The cheap ones transfer directly to a NumPy pipeline: max residual after Kabsch, condition number of the inlier point covariance, and the spanned-area test (all are a few lines on the inlier set). The dense depth/normal/colour test and Endres' EMM are the depth-map-level analogues; both are documented as helping mainly on hard data and little on fr1.
- Edge weighting: the current scheme (fixed 5 cm / 3° for every edge) is the same kind of choice as ORB-SLAM2's identity information. The alternatives documented above are: covariance from the fit (DVO-SLAM), a count/geometry-based information matrix (Open3D), limiting loop covariance to no better than the best odometry edge (RTAB-Map `RGBD/LoopCovLimited`), or dropping relative-pose edges and keeping the 3D point correspondences as residuals (BundleFusion), which weights each pair by its number and spread of matches automatically.
- For a pose graph whose slow component currently comes from the input prior, the edges that matter against drift are the long-gap ones. The earlier pilot result quoted in the brief (depth-only alignment with gaps up to 32 removed a scale drift) fits the table: gaps 11–40 already contain several hundred verified pairs per sequence that the current 1/3/10 scheme does not use.

### Gaps
- No source found that measures relative-pose error of feature-based RGB-D registration as a function of viewpoint change or frame gap on TUM data. Kerl's Fig. 3 (error grows with distance from the reference frame) and Endres' remark on far features are qualitative.
- How RTAB-Map sets the covariance of loop-closure links is not stated in the paper text I read.
- ElasticFusion's numeric acceptance thresholds are not in the RSS paper; they would have to be read from its source code.
- BAD SLAM's translation/angle consistency thresholds are not given in the paper.
- ICP / point-to-plane refinement of loop edges: only RTAB-Map's and Open3D's parameters were collected; no accuracy comparison (feature-only vs. ICP-refined) was found.
- The meaning of Open3D's `preference_loop_closure` option is not explained in the tutorial I could reach (the docs site timed out). The reconstruction system's config holds two values, `preference_loop_closure_odometry = 0.1` and `preference_loop_closure_registration = 5.0` ([initialize_config.py](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/initialize_config.py)); how they act inside the optimiser is unverified.

---

## 3. False loop closures (perceptual aliasing) and how front ends reject them

### Takeaway
Raw feature matching between arbitrary indoor frame pairs is mostly wrong (BundleFusion: 11–27 % precision for raw SIFT pair detections; Choi et al.: below 20 % for geometric registration), but two or three stacked checks bring precision to 90–100 %, and every system then adds a last line of defence after optimisation (residual pruning or a robust formulation). False loops are documented on the fr1 set itself: DVO-SLAM reports incorrect loop closures on fr1/floor and fr1/plant.

### Cited Findings
- BundleFusion, loop-closure precision / recall on augmented ICL-NUIM (synthetic), per stage (raw SIFT → + key-point filter → + surface-area and dense verification → after optimisation pruning): Living 1 precision 27.0 / 98.0 / 98.2 / 100 %, recall 47.5 / 40.3 / 39.5 / 39.3 %; Living 2 precision 25.3 / 92.1 / 92.4 / 100 %, recall 49.3 / 47.4 / 45.9 / 45.7 %; Office 1 precision 14.1 / 97.7 / 99.6 / 100 %, recall 49.1 / 48.7 / 48.0 / 47.7 %; Office 2 precision 10.9 / 90.2 / 96.2 / 100 %, recall 46.0 / 42.4 / 42.1 / 42.0 %. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- BundleFusion post-optimisation pruning: after each optimisation the maximum residual is found; if it exceeds 0.05 m (0.16 m for Kinect data), all correspondences between the two frames involved are removed and the optimisation is repeated. "The vast majority of false loop closures are filtered out through the verification steps, and the optimization pruning effectively removes the rest." — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- BundleFusion discards a whole chunk if, after local optimisation, the dense verification error of any pair in it exceeds 0.05 m. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- Choi et al.: "the precision of even the highest-performing geometric registration algorithms is below 20 %"; with the line-process optimisation and pruning of loop closures whose weight l_ij < 0.25, average precision rises from 19.6 % to 97.7 % while recall drops by 1.4 %. "A single optimization aligns the scene and identifies the outliers even if they outnumber veridical matches." — [Choi et al. 2015](https://www.cv-foundation.org/openaccess/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- Choi et al. accept a pairwise alignment as a candidate if more than 30 % of the transformed fragment overlaps the other; correctness is judged with a 0.2 m RMSE threshold on ground-truth correspondences. The prior on each line-process variable is (√l_ij − 1)², with a weight proportional to the average correspondence-set size and the squared distance threshold (symbols partly garbled in my text extraction). — [Choi et al. 2015](https://www.cv-foundation.org/openaccess/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- Open3D implements this: `GlobalOptimizationOption(max_correspondence_distance, edge_prune_threshold=0.25, reference_node=0)`; a first pass over all edges gives false alignments among the uncertain edges small line-process weights, they are pruned, and a second pass runs without them. "Pairwise registration is error-prone"; false alignments can outnumber correct ones. — [Open3D multiway_registration notebook](https://raw.githubusercontent.com/isl-org/Open3D/main/docs/jupyter/pipelines/multiway_registration.ipynb)
- RGB-D SLAM v2 on aliasing: man-made environments "usually contain repetitive structures, e.g., the same type of chair, window or repetitive wallpapers. Given enough similar features through such identical instances the corresponding feature matches between two images result in the estimation of a bogus transformation." A minimum-match threshold high enough to exclude these "comes with a performance penalty in scenarios without the mentioned ambiguities". — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- RGB-D SLAM v2 back-end defence: after initial convergence, edges whose error term (Mahalanobis distance between the measured and the optimised relative pose) exceeds a threshold are pruned and optimisation continues. On fr2/pioneer_slam this "drastically improved" accuracy, best in combination with the EMM. On the fr1 set, neither the EMM nor edge pruning improved results: "the error in the 'fr1' dataset does not stem from individual misalignments". — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)
- DVO-SLAM: "The high drift values on the fr1/floor and fr1/plant (v) datasets stem from incorrect loop closures" (RPE 0.232 m/s and 0.191 m/s after optimisation versus 0.090 and 0.062 m/s before). — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- RTAB-Map: after optimisation, if a link's transformation has changed by more than `RGBD/OptimizeMaxError` times its translational variance, all loop-closure and proximity links added by the new node are rejected. The current source default is 3.0 (0 disables); the paper text, as summarised by the fetch tool, gives a default of 1. The paper reports that no wrong loop closures were accepted in its results. — [rtabmap Parameters.h](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h); [Labbé & Michaud](https://arxiv.org/abs/2403.06341)
- RTAB-Map offers robust optimisation with Vertigo (`Optimizer/Robust`, default false; g2o and GTSAM only) and a distance gate `RGBD/MaxLoopClosureDistance` (default 0 = off) that rejects loops whose estimated position is too far from the map. — [rtabmap Parameters.h](https://raw.githubusercontent.com/introlab/rtabmap/master/corelib/include/rtabmap/core/Parameters.h)
- Temporal / neighbourhood consistency: DBoW2 found "a big improvement between k = 0 and k > 0" consistent previous detections and chose k = 3; with the geometric check it reports no false positives on its evaluation datasets with default parameters. ORB-SLAM2 requires 3 consecutive consistent keyframe detections. BAD SLAM requires the alignments to keyframes m−1, m and m+1 to agree. — [Gálvez-López & Tardós 2012](http://doriangalvez.com/papers/GalvezTRO12.pdf); [ORB_SLAM2 LoopClosing.cc](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/src/LoopClosing.cc); [Schöps et al. 2019](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- Choi et al. cite switchable constraints (Sünderhauf & Protzel), expectation maximisation (Lee et al.) and dynamic covariance scaling (Agarwal et al.) as related robust pose-graph formulations and compare loop-closure precision against the first two. — [Choi et al. 2015](https://www.cv-foundation.org/openaccess/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- An ablation on a large collection of sequences (TUM RGB-D, ICL-NUIM, InteriorNet) ran ORB-SLAM2 with and without loop closure and reports that loop closure did not significantly change robustness (search-summary level only; I did not read the full text). — [arXiv 1910.04755, pre](https://arxiv.org/abs/1910.04755)

### Inferences
- **[own]** In my all-pairs run, the ratio-test match count alone does not separate revisits from non-revisits: among pairs more than 40 frames apart, 3,499 (fr3) and 3,996 (fr1) had at least 30 ratio-test matches, but only 649 and 1,730 of them reached 30 RANSAC inliers. In fr3 the far pairs that failed the rigid test (fewer than 12 inliers) still had a median of 22 ratio matches, a 95th percentile of 49 and a maximum of 132. So a match-count threshold without a rigid-transform test would admit thousands of wrong edges on these desk scenes.
- How often false loops survive a 3D-3D test on these two sequences is not something I could measure (no ground truth read). The indirect evidence is reassuring: at ≥30 inliers the fr3 band where no revisit is expected is empty, and the accepted far pairs form a compact block (training frames 0–19 against 130–185) rather than scattered hits.
- The checks stack naturally for an offline pose graph: (1) rigid 3D-3D RANSAC with an inlier-count floor of about 20–30; (2) degenerate-geometry tests on the inliers (condition number, spanned area); (3) neighbourhood consistency, which with all pairs available means requiring that (i, j) is supported by verified pairs (i±1, j) or (i, j±1) whose composed transforms agree, the offline analogue of ORB-SLAM2's 3 consecutive detections and BAD SLAM's m−1/m/m+1 test; (4) after optimisation, prune edges with large residual and re-optimise (BundleFusion, Endres, Open3D, RTAB-Map all do this). The existing Huber loss is a weaker form of (4).
- With a weak prior towards drifted input poses, an accepted false loop is less dangerous than in pure SLAM (the prior resists it), but a robust loss alone will also down-weight *true* loops that disagree strongly with a drifted prior. That is the usual argument for pruning by residual against the *other relative edges* rather than against the prior. This is my reasoning, not a cited result.

### Gaps
- No published count of false loop-closure detections on fr1/desk or fr3/long_office_household specifically. The only fr1 evidence is DVO-SLAM's remark about fr1/floor and fr1/plant and Endres' statement that outlier rejection did not help on fr1.
- Robust back ends (switchable constraints, DCS, pairwise-consistency maximisation, graduated non-convexity) were not researched here beyond Choi et al.'s citations; they belong to the back-end part of the investigation.
- A 2025 preprint on loop verification with a trajectory prior in repetitive environments (ROVER, [arXiv 2508.13488](https://arxiv.org/abs/2508.13488)) surfaced in a search but was not read; the search snippet states that ORB-SLAM2's default geometric-verification threshold is 40 inliers, which matches the code.

---

## 4. What is known about loops in fr1/desk and fr3/long_office_household, and reported ATE

### Takeaway
Both sequences revisit places. fr3/long_office_household is one large loop whose end overlaps its beginning (TUM description; ORB-SLAM2 reports a single loop there), and fr1/desk is a set of sweeps over four desks with repeated revisits (DVO-SLAM detects a return to the view of frame 50 around frames 420–450). My all-pairs check agrees: in fr3 only the first ~20 training frames are re-observed, by frames 130–185; in fr1, 173 of 215 training frames have a verified partner more than 40 frames away. Published full-system ATE RMSE is 1.6–2.6 cm on fr1/desk and 1.0–3.5 cm on fr3/office; the few loop ablations that exist show gains of 0.2–0.8 cm on these two sequences.

### Cited Findings

**Sequence descriptions (TUM benchmark page)**
- fr1/desk: "This sequence contains several sweeps over four desks in a typical office environment". Duration 23.40 s, ground-truth trajectory length 9.263 m, average translational velocity 0.413 m/s, average angular velocity 23.327 °/s, trajectory dimensions 2.42 m × 1.34 m × 0.66 m. — [TUM RGB-D benchmark download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
- fr3/long_office_household: "The Asus Xtion sensor was moved along a large round through a household and office scene with much texture and structure. The end of the trajectory overlaps with the beginning so that there is a large loop closure." Duration 87.09 s, trajectory length 21.455 m, average translational velocity 0.249 m/s, average angular velocity 10.188 °/s, dimensions 5.12 m × 4.89 m × 0.54 m. — [TUM RGB-D benchmark download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
- For contrast, fr1/room is the fr1 sequence the page singles out for loops: it "continues around the (outer) wall of the room until the loop is closed" and "is well suited for evaluating how well a SLAM system can cope with loop-closures". — [TUM RGB-D benchmark download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)

**Evidence of loops from the systems**
- ORB-SLAM2 timing experiment: fr3_office contains one loop, with a loop size of 225 keyframes. — [Mur-Artal & Tardós 2017](https://arxiv.org/abs/1610.06475)
- DVO-SLAM Fig. 3 (fr1/desk, frame 50 against all frames): the entropy ratio "increases again, when the camera returns to the vicinity where frame 50 was captured (frames 420–450)"; frames 84, 250 and 436 are shown as examples, with a loop closure detected at the second peak. — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- ElasticFusion: among fr1/desk, fr2/xyz, fr3/office and fr3/nst, "Only on fr3/nst does a global loop closure occur". So its gains on fr1/desk and fr3/office come from local model-to-model loops. — [Whelan et al. 2015](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf)
- DVO-SLAM used 67 keyframes on fr1/desk and 168 on fr3/office. — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- BundleFusion describes the TUM sequences as covering "only small scenes and simple camera trajectories", with fewer loop closures than its own data. — [Dai et al. 2017](https://arxiv.org/abs/1604.01093)

**Table A. ATE RMSE of full systems (cm; all include their loop closure / global optimisation unless noted)**

| System | fr1/desk | fr3/office | Source of the number | Note |
|---|---|---|---|---|
| ORB-SLAM2 (RGB-D) | 1.6 | 1.0 | [ORB-SLAM2 paper](https://arxiv.org/abs/1610.06475) | DBoW2 loops + pose graph + full BA |
| BundleFusion (full) | 1.6 | 2.2 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | global sparse + dense optimisation |
| BundleFusion, sparse only "(s)" | 1.9 | 2.9 | same | not a loop ablation |
| BundleFusion, sparse + local dense "(sd)" | 1.7 | 2.8 | same | not a loop ablation |
| BAD SLAM | 1.7 | 1.7 | [BAD SLAM Table 2](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) | with intrinsics + depth-deformation optimisation |
| BAD SLAM, fixed intrinsics | 3.6 | 2.5 | same | |
| ElasticFusion | 2.0 | 1.7 | [ElasticFusion Table I](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf) | local loops only on these two |
| DVO-SLAM | 2.1 | 3.5 | [Kerl et al. Table III](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) | keyframes + pose graph |
| RGB-D SLAM (earlier version, as cited by others) | 2.3 | 3.2 | [Kerl Table III](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) (fr1/desk); [ElasticFusion Table I](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf) (both) | |
| RGB-D SLAM v2 | 2.6 | not reported | [Endres et al. Table I](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf) | median 2.1, max 7.3 cm; 547 frames; candidates 2/2/5 |
| RTAB-Map, ORB2-RTAB odometry | 1.9 | 1.7 | [RTAB-Map Table 6](https://arxiv.org/abs/2403.06341) | "all errors include loop closures" |
| RTAB-Map, F2M odometry | 2.9 | 2.1 | same | |
| RTAB-Map, F2F odometry | 7.2 | 2.6 | same | |
| RTAB-Map, Fovis odometry | 4.8 | 5.1 | same | |
| RTAB-Map, DVO odometry | 5.9 | 10.8 | same | |
| VoxelHashing | 2.3 | 2.3 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | frame-to-model, no loop closure |
| Kintinuous | 3.7 | 3.0 | [ElasticFusion Table I](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf) | |
| MRSMap | 4.3 | 4.2 | same | |
| Redwood (rigid; Choi et al.) | 2.7 | 3.0 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | offline, geometry only |
| Submap BA | 2.2 | 3.5 | same | |
| RGBiD-SLAM | 3.2 | 6.4 | [RTAB-Map Table 6](https://arxiv.org/abs/2403.06341) | as listed there |
| KinFu (PCL KinectFusion) | 5.7 | 6.4 | [Kerl Table III](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) | no loop closure; the fr3 value is my reading of a misaligned extracted row |

- Conflict to note: RGB-D SLAM on fr1/desk is 2.3 cm in the tables of Kerl, ElasticFusion, BundleFusion and BAD SLAM, but 2.6 cm in Endres et al. 2014 itself and in the ORB-SLAM2 and RTAB-Map tables. These are different versions/runs of the system. — [Endres et al. 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf); [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- The ORB-SLAM2, BAD SLAM and RTAB-Map tables repeat the ElasticFusion (2.0 / 1.7), DVO-SLAM (2.1 / 3.5), Kintinuous (3.7 / 3.0) and BundleFusion (1.6 / 2.2) values, so these agree across four independent tables. — [ORB-SLAM2 paper](https://arxiv.org/abs/1610.06475); [RTAB-Map Table 6](https://arxiv.org/abs/2403.06341)
- BAD SLAM's comment on these numbers: "the feature-based ORB-SLAM2 outperforms all direct methods. This is likely caused by effects such as rolling shutter, asynchronous RGB and depth frames, and depth distortion." Its own result improves from 3.6 to 1.7 cm on fr1/desk when intrinsics and depth deformation are optimised. — [Schöps et al. 2019](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- RTAB-Map's authors attribute ORB-SLAM2's better accuracy than ORB2-RTAB to its global bundle adjustment after loop closure. — [Labbé & Michaud](https://arxiv.org/abs/2403.06341)

**Table B. With / without loop closure or global optimisation (the only ablations found for these sequences)**

| System | Metric | Setting | fr1/desk | fr3/office | Source |
|---|---|---|---|---|---|
| ElasticFusion | ATE RMSE | frame-to-model tracking only (all deformations off; **odometry-only**) | 2.2 cm | 2.5 cm | [Whelan et al. Table I](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf) |
| ElasticFusion | ATE RMSE | full (local loops; no global loop fired) | 2.0 cm | 1.7 cm | same |
| DVO-SLAM | RPE translational drift RMSE (m/s) | frame-to-frame (**odometry-only**) | 0.036 | not reported | [Kerl et al. Table II](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) |
| DVO-SLAM | RPE (m/s) | frame-to-keyframe (**odometry-only**) | 0.030 | not reported | same |
| DVO-SLAM | RPE (m/s) | keyframes + pose-graph optimisation | 0.024 | not reported | same |
| DVO-SLAM | ATE RMSE, mean over fr1 sequences except fr1/floor | frame-to-frame vs. keyframes + pose graph | 19 cm vs. 7 cm (mean over the set, not fr1/desk alone) | – | [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) |

- DVO-SLAM summary of the ablation: keyframes improve RPE by 16 % on average over fr1, pose-graph optimisation raises this to 20 %; "the main benefit of pose graph optimization lies in the correction of the long term drift". — [Kerl et al. 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- ElasticFusion: "a uniform increase in accuracy is achieved when active to inactive model deformations are used". — [Whelan et al. 2015](https://www.doc.ic.ac.uk/~bglocker/pdfs/whelan2015rss.pdf)

### Inferences
- **[own] Loop structure of the training frames, from the all-pairs 3D-3D check (≥30 inliers at 5 cm; ground truth not read):**
  - **fr3/long_office_household (186 training frames):** 649 accepted pairs more than 40 frames apart, with a maximum gap of 185. Their earlier frame lies in training indices 0–19 for 639 of them (the other 10 start around index 140–144), and their later frame lies in 130–185. Gaps 81–120 contain no accepted pair. 70 of 186 frames have an accepted partner more than 40 frames away. Strongest pairs: (11, 178) with 338 inliers, (12, 176) with 333, (8, 162) with 305. This is one large loop: the last ~55 training frames see what the first ~20 saw. Frames in the middle of the trajectory (roughly 20–130) have no accepted partner more than 40 frames away and are constrained only through the chain of shorter-gap edges.
  - **fr1/desk (215 training frames):** 1,730 accepted pairs more than 40 frames apart, maximum gap 191; 173 of 215 frames have an accepted partner more than 40 frames away, and the median over frames of the largest accepted gap is 124. Accepted pairs exist in every gap band. In 20-frame blocks, the block-to-block counts show frames 20–39 re-observed by frames 120–219, frames 0–19 by 160–179, frames 40–59 by 100–139, frames 140–159 by 180–219. Strongest pairs: (18, 162) with 305 inliers, (20, 162) with 303. This is a densely revisited scene.
- Consistency check with the literature: Kerl's raw-frame pair "50 ↔ 420–450" in fr1/desk maps to roughly training index 19 ↔ 157–169 (every 2nd associated frame, three quarters of those in the training split; approximate because association drops some frames). My strongest pairs are 15–21 ↔ 162–166. The two agree.
- What loops can and cannot do for the two drift types in the brief. In fr3 the single loop compares the start with the end of a 21 m path, exactly where an accumulated scale drift of 1.15–1.62 % (0.25–0.35 m) or yaw drift (2–3.5°) is largest, so the loop edges carry a strong signal; but they pin only the two ends, and the correction is spread over the middle by the consecutive edges. In fr1 the revisits are spread over the whole sequence, so loop edges constrain drift almost everywhere. Whether this actually lowers the error depends on the back end (prior weight versus edge weight), which is outside this note.
- The published ablations suggest modest expectations on an *odometry-grade* trajectory: ElasticFusion gains 0.2 cm on fr1/desk and 0.8 cm on fr3/office from loops. The drifted inputs in the brief are worse than odometry (e.g. 4.82 cm input error on fr3 with yaw drift), so the potential gain is larger than these ablations show.
- The brief's zero-mean-noise results (about 2.4 cm on fr1, 1.8 cm on fr3) are in the same range as the published full-system ATE in Table A. They are not directly comparable: the published numbers use all frames and ATE RMSE after alignment, and I do not know the exact metric behind the brief's figures.

### Gaps
- No published odometry-only (loop closing disabled) ATE for ORB-SLAM2, RTAB-Map, BundleFusion, BAD SLAM or RGB-D SLAM v2 on fr1/desk or fr3/long_office_household was found. RTAB-Map's table states that all values include loop closures; it does not say whether loops were actually detected on each sequence.
- The TUM page's introductory text may describe the "desk" dataset as containing several loop closures; this came from a tool summary of a long page and I could not confirm the wording, so I do not rely on it.
- The PSM SLAM row of the BAD SLAM table extracted ambiguously (1.6 cm on fr1/desk, a value of 3.1 that is probably fr3/office); not used.
- My loop-structure numbers are from one run with one parameter setting and were not validated against ground truth.

---

## 5. Reusable CPU-friendly tools and licences

### Takeaway
Everything needed for detection and verification is available in the stack already in use (OpenCV + NumPy/SciPy, Apache-2.0). Open3D (MIT) is the one extra library that offers a ready-made pose graph with uncertain loop edges and line-process pruning. The SLAM systems themselves are poor fits for reuse: ORB-SLAM2 and RGB-D SLAM v2 are GPL, ElasticFusion and BundleFusion are non-commercial and GPU-bound, BAD SLAM needs CUDA.

### Cited Findings

| Tool | What it offers for this task | Licence | Source |
|---|---|---|---|
| OpenCV | SIFT, ORB, brute-force / FLANN matching, PnP RANSAC; already used by the current step | Apache-2.0 | [GitHub licence metadata](https://api.github.com/repos/opencv/opencv/license) |
| Open3D | RGB-D odometry returning an information matrix; `PoseGraph` with `uncertain` loop edges; `global_optimization` with `edge_prune_threshold`; information matrix from point clouds | MIT | [Open3D LICENSE](https://raw.githubusercontent.com/isl-org/Open3D/main/LICENSE); [multiway registration notebook](https://raw.githubusercontent.com/isl-org/Open3D/main/docs/jupyter/pipelines/multiway_registration.ipynb) |
| COLMAP / pycolmap | `match_exhaustive`, `match_sequential`, `match_vocabtree`, `match_spatial`, `verify_matches`, two-view geometry estimation; can be forced to CPU; RGB only (no depth in verification) | "new BSD" | [COLMAP LICENSE](https://raw.githubusercontent.com/colmap/colmap/main/LICENSE); [pycolmap docs](https://colmap.github.io/pycolmap/index.html) |
| hloc (Hierarchical-Localization) | retrieval + matching pipelines on top of COLMAP | Apache-2.0 | [GitHub licence metadata](https://api.github.com/repos/cvg/Hierarchical-Localization/license) |
| DBoW2 | bag-of-words vocabulary and database (C++) | BSD-style (custom text: "Redistribution and use in source and binary forms…") | [DBoW2 LICENSE.txt](https://raw.githubusercontent.com/dorian3d/DBoW2/master/LICENSE.txt) |
| DBoW3 | same, generic descriptors (C++) | BSD-style (custom text) | [DBow3 LICENSE.txt](https://raw.githubusercontent.com/rmsalinas/DBow3/master/LICENSE.txt) |
| pyDBoW3 | Python wrapper for DBoW3 | MIT | [GitHub licence metadata](https://api.github.com/repos/foxis/pyDBoW3/license) |
| FBoW | "extremely optimized version of the DBow2/DBow3 libraries" using AVX/SSE; "Only depends on OpenCV" | not determined | [fbow README](https://raw.githubusercontent.com/rmsalinas/fbow/master/README.md) |
| DLoopDetector | DBoW2-based loop detector with temporal and geometric checks (C++) | BSD-style (custom text) | [DLoopDetector LICENSE.txt](https://raw.githubusercontent.com/dorian3d/DLoopDetector/master/LICENSE.txt) |
| RTAB-Map | full SLAM library; BSD if OpenCV is built without the non-free module; the ROS `rtabmap_python` package is described as Python helpers for reading/writing RTAB-Map's binary formats | BSD | [RTAB-Map project page](https://introlab.github.io/rtabmap); [rtabmap_python on ROS index](https://index.ros.org/p/rtabmap_python/) |
| AnyLoc | learned place recognition | BSD-3-Clause (DINOv2: Apache-2.0) | [AnyLoc licence metadata](https://api.github.com/repos/AnyLoc/AnyLoc/license); [dinov2 licence metadata](https://api.github.com/repos/facebookresearch/dinov2/license) |
| ORB-SLAM2 | reference implementation of the loop logic quoted above | GPLv3 | [ORB_SLAM2 LICENSE.txt](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/LICENSE.txt) |
| RGB-D SLAM v2 | reference implementation of EMM / candidate sampling | GPL-3.0 | [GitHub licence metadata](https://api.github.com/repos/felixendres/rgbdslam_v2/license) |
| ElasticFusion | – | Imperial College licence agreement (custom, restrictive) | [ElasticFusion LICENSE.txt](https://raw.githubusercontent.com/mp3guy/ElasticFusion/master/LICENSE.txt) |
| BundleFusion | – | CC BY-NC-SA 4.0 | [BundleFusion LICENSE.txt](https://raw.githubusercontent.com/niessner/BundleFusion/master/LICENSE.txt) |
| BAD SLAM | – | BSD-3-Clause; requires CUDA (compute capability ≥ 5.3) and OpenCV 3.x | [ETH3D/badslam README](https://github.com/ETH3D/badslam) |

- Open3D's reconstruction-system defaults relevant to reuse: `n_frames_per_fragment = 100`, `n_keyframes_per_n_frame = 5`, `depth_min = 0.3`, `depth_max = 3.0`, `depth_diff_max = 0.07`, `voxel_size = 0.05`, `preference_loop_closure_odometry = 0.1`, `preference_loop_closure_registration = 5.0`, `global_registration = "ransac"`, `icp_method = "color"`. — [initialize_config.py](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/initialize_config.py)
- In Open3D's fragment builder, loop pairs are attempted only if OpenCV is available (the feature-based initialisation is required for non-consecutive pairs). — [make_fragments.py](https://raw.githubusercontent.com/isl-org/Open3D/main/examples/python/reconstruction_system/make_fragments.py)
- COLMAP's vocabulary-tree loop detection needs a pre-trained vocabulary tree (downloaded and cached automatically). — [COLMAP tutorial](https://colmap.github.io/tutorial.html)

### Inferences
- The smallest change that adds loop edges is to extend the existing SIFT + depth + RANSAC/Kabsch step from gaps {1, 3, 10} to all pairs (or all pairs above some match count) and keep the same solver; no new dependency is needed. My benchmark did exactly this with OpenCV + NumPy.
- Open3D is the natural second option if a tested implementation of "uncertain edges + pruning" is wanted instead of writing residual pruning by hand: its pose graph accepts arbitrary relative transforms and information matrices, so edges produced by the existing step can be fed in. Whether it is installed in the project environment was not checked.
- Bag-of-words libraries (DBoW2/3, FBoW, pyDBoW3) and learned retrieval bring nothing at this sequence length, given the measured all-pairs cost.
- pycolmap's verification is 2D-2D (essential / fundamental / homography), which ignores the metric depth that makes the 3D-3D test discriminative and scale-aware; it is less suited here than the existing depth-based test.

### Gaps
- FBoW's licence was not found at the paths tried (no LICENSE file retrieved; the repository API lookup failed), so it is left undetermined.
- I found no evidence of RTAB-Map Python bindings that expose loop-closure detection; the only Python package located is the I/O helper above. Not exhaustively searched.
- pycolmap's API index lists matching and verification functions; I did not verify a pose-graph-free bundle-adjustment entry point or CPU SIFT timing in pycolmap.
- hloc was not examined beyond its licence.
- Windows installability of Open3D / pycolmap in the project's environment was not tested.
