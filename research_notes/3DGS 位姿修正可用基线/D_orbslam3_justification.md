# D — Does the literature justify ORB-SLAM3 (RGB-D) as the external reference for pose correction in 3DGS?

How to read this file
- **[V]** = text or table read by me in the arXiv HTML full text (raw page text, not a summary). **[S]** = obtained only through a summarising fetch tool; check before citing. **[I]** = my inference.
- "ORB2" = ORB-SLAM2, "ORB3" = ORB-SLAM3. They are never merged here.
- All ATE values are RMSE in cm unless stated. Triples are fr1/desk / fr2/xyz / fr3/office, followed by the paper's average where given.
- arXiv HTML shows the latest arXiv version. Table numbers can differ from the conference version.

**Short answer.** The choice is defensible as an *external, prior-free reference that re-estimates the trajectory from the video*. It is not defensible as "the literature shows ORB-SLAM3 is more accurate than 3DGS-based pose optimisation". On exactly our two sequences the published ORB3 reruns (fr1/desk 1.72–5.06, fr3/office 1.04–1.70) do not consistently beat MonoGS (1.50 / 1.49). The strong 1.60 / 1.00 numbers in 3DGS tables belong to ORB2, not ORB3.

## 1. Which papers compare ORB-SLAM2/3 directly with 3DGS-based tracking on trajectory error?

### Takeaway
Most 3DGS-SLAM tables list ORB2 with the numbers copied from its 2017 paper (1.60 / 0.40 / 1.00). Genuine ORB3 RGB-D reruns are few and disagree strongly on fr1/desk. Several author groups state in words that classical feature-based tracking is ahead on TUM. Those statements concern ORB2, or three-sequence averages that fr2/xyz pulls down.

### Cited Findings

**Table 1. ORB-SLAM3 RGB-D on TUM: every value found**

| Paper | fr1/desk | fr2/xyz | fr3/office | Avg | Rerun or copied | Source |
|---|---|---|---|---|---|---|
| Photo-SLAM (CVPR 2024), Table 2 | 1.724 | 0.385 | 1.698 | – (1.27 [I]) | Rerun: "all compared methods using their official code"; mean of five runs | [V] [Photo-SLAM](https://arxiv.org/html/2311.16728) |
| SEGS-SLAM, Table 11 (and 3) | **5.056** | 0.390 | 1.143 | 2.196 | Rerun (only GS-SLAM is copied); mean of five runs; ATE on all frames | [V] [SEGS-SLAM](https://arxiv.org/html/2501.05242) |
| TAMBRIDGE, Table 1 | 2.06 | 0.33 | 1.04 | – (1.14 [I]) | Not established | [V] [TAMBRIDGE](https://arxiv.org/html/2405.19614) |
| Raspberry Pi 5 benchmark, Table VIII, full resolution | 2.4 | – | – | – | Rerun, single run, no lens-distortion correction, SE(3) alignment | [V] [Pi 5 benchmark](https://arxiv.org/html/2611.16472) |
| GS-ICP SLAM, Table 2 | 1.7 | 0.4 | 1.7 | 1.3 | Copied: "the results of ORB-SLAM3 and Photo-SLAM are obtained from [12]" (Photo-SLAM) | [V] [GS-ICP SLAM](https://arxiv.org/html/2403.12550) |
| Dual Covariance GS SLAM, Table I | 1.7 | 0.4 | 1.7 | 1.3 | Says ORB3 was evaluated with the public implementation, but the row equals the rounded Photo-SLAM numbers, so possibly copied [I] | [V] [Dual Covariance](https://arxiv.org/html/2609.25746) |

**Table 2. ORB-SLAM2 RGB-D on TUM**

| Paper | fr1/desk | fr2/xyz | fr3/office | Avg | Origin |
|---|---|---|---|---|---|
| ORB2 paper, Table III | 1.6 | – | 1.0 | – | Original; median of 5 runs [V] [ORB-SLAM2](https://ar5iv.labs.arxiv.org/html/1610.06475) |
| MonoGS, Table 1 | 1.60 | 0.40 | 1.00 | 1.00 | Copied, "from iMAP" [V] [MonoGS](https://arxiv.org/html/2312.06741) |
| RTG-SLAM, Table 2 | 1.60 | 0.40 | 1.00 | 1.00 | Same values [V] [RTG-SLAM](https://arxiv.org/html/2404.19706) |
| GSORB-SLAM, Table I | 1.60 | 0.40 | 1.00 | 1.00 | Same values [V] [GSORB-SLAM](https://arxiv.org/html/2410.11356) |
| SplaTAM, Table 1 (5 sequences) | 1.60 | 0.40 | 1.00 | 1.98 | Copied from Point-SLAM; also desk2 2.20, room 4.70 [V] [SplaTAM](https://arxiv.org/html/2312.02126) |
| 2DGS-SLAM, Table III | 1.6 | 0.4 | 1.0 | 2.0 (5 seq.) | Same values [V] [2DGS-SLAM](https://arxiv.org/html/2506.00970) |
| GauS-SLAM, Table 2 | – | 0.40 | 1.00 | – | Same values [V] [GauS-SLAM](https://arxiv.org/html/2505.01934) |

**Table 3. 3DGS-based trackers in the same tables**

| Table | System | fr1/desk | fr2/xyz | fr3/office | Avg |
|---|---|---|---|---|---|
| [MonoGS T1](https://arxiv.org/html/2312.06741) | MonoGS (no loop closure) | 1.50 | 1.44 | 1.49 | 1.47 |
| [SEGS-SLAM T11](https://arxiv.org/html/2501.05242), all rerun except GS-SLAM | MonoGS | 1.531 | 1.440 | 1.535 | 1.502 |
| same | RTG-SLAM (ICP + ORB-style back end) | 1.582 | 0.377 | 0.996 | 0.985 |
| same | Photo-SLAM (ORB3 based) | 3.578 | 0.337 | 1.696 | 1.870 |
| same | SplaTAM | 5.102 | 1.339 | 3.329 | 4.215 (as printed; the three values average 3.26) |
| same | GS-ICP SLAM | 3.539 | 2.251 | 2.972 | 2.921 |
| same | SEGS-SLAM (ORB3 based) | 3.187 | 0.370 | 1.026 | 1.528 |
| [GSORB-SLAM T1](https://arxiv.org/html/2410.11356) | GSORB-SLAM (ORB + 3DGS jointly) | 1.48 | 0.39 | 0.88 | 0.91 |
| [GS-ICP T2](https://arxiv.org/html/2403.12550) | GS-ICP SLAM | 2.7 | 1.8 | 2.7 | 2.4 |
| [Dual Covariance T I](https://arxiv.org/html/2609.25746) | Dual Covariance GS SLAM | 1.94 | 1.55 | 2.23 | 1.91 |

**Wider TUM set, ORB3 rerun** — [Dual Covariance, Table II](https://arxiv.org/html/2609.25746) [V]

| Method | desk2 | fr1/xyz | room | 360 | rpy | s_tex | avg |
|---|---|---|---|---|---|---|---|
| ORB3 | 2.23 | 1.06 | 6.47 | 20.93 | 0.43 | 0.98 | **5.35** |
| Photo-SLAM (ORB3 based) | 2.77 | 1.00 | 6.95 | 21.6 | 0.31 | 0.99 | 5.60 |
| Dual Covariance | 3.83 | 1.47 | 16.23 | 17.13 | 2.24 | 1.82 | 7.12 |
| Spectral GS-SLAM | 12.18 | 1.44 | 17.35 | 29.24 | 2.34 | 3.80 | 11.06 |
| GS-ICP SLAM | 13.34 | 1.43 | 18.08 | 42.30 | 2.51 | 2.14 | 13.30 |
| SGAD-SLAM | 7.21 | 1.40 | 27.87 | 80.14 | 15.19 | 2.13 | 22.33 |

This is the best single table for "ORB3 is more accurate than 3DGS trackers on TUM". Its 3DGS systems are ICP-based; no photometric tracker such as MonoGS is in it.

**What the authors say in words** (all [V])
- FOR, about **ORB3**: "ORB-SLAM3 runs faster without the requirement of GPU and has higher accuracy regarding localization. It is shown that the classical method still has advantages in terms of robustness and generalization." The comparison there is with *learning-based* methods "e.g., DROID-SLAM and Go-SLAM", not with 3DGS tracking. — [Photo-SLAM, "On TUM"](https://arxiv.org/html/2311.16728)
- FOR, about **ORB3**: "Decoupled method [12] and its baseline method [4] show better performance" (Photo-SLAM and ORB3, vs coupled systems on TUM). — [GS-ICP SLAM, Sec. 4.2](https://arxiv.org/html/2403.12550)
- FOR, about **ORB2**: "feature-based methods (ORB-SLAM2) still outperform dense methods on this benchmark." — [SplaTAM](https://arxiv.org/html/2312.02126)
- FOR, about **ORB2**: 2DGS-SLAM beats Kintinuous and ElasticFusion "but still falls slightly short of ORB-SLAM2". — [2DGS-SLAM](https://arxiv.org/html/2506.00970)
- FOR, version not named: "Though ORB-SLAM is best in terms of ATE (Tab.1 main)…" (Table 1 lists ORB2). — [MonoGS, supp. 9.4](https://arxiv.org/html/2312.06741)
- FOR, general: tracking results highlight "the advantage of indirect visual SLAM in terms of localization accuracy". — [SEGS-SLAM](https://arxiv.org/html/2501.05242)
- NEUTRAL: RTG-SLAM "achieves tracking accuracy comparable with classical SLAM methods on the real-world data". — [RTG-SLAM](https://arxiv.org/html/2404.19706)
- AGAINST: "our system surpasses ORB-SLAM in the fr1 sequences, narrowing the gap between Map-centric SLAM and the state-of-the-art sparse frame-centric methods." — [MonoGS](https://arxiv.org/html/2312.06741)
- AGAINST: "Our method outperforms other baseline methods, including the state-of-the-art ORB-SLAM2." — [GSORB-SLAM](https://arxiv.org/html/2410.11356)

### Inferences
- **Sequence by sequence, on our two scenes:**
  - fr1/desk: MonoGS (1.50; 1.53 in the SEGS rerun) is better than every ORB3 value found (1.72, 2.06, 2.4, 5.06) and slightly better than ORB2 (1.60).
  - fr3/office: ORB2 (1.00) is clearly better than MonoGS (1.49). ORB3 is better in two sources (1.04, 1.14) and worse in one (1.70).
- The ORB advantage in three-sequence averages comes largely from fr2/xyz (0.4 vs about 1.4), which we do not use.
- The ORB3 spread on fr1/desk (1.72–5.06) is larger than most gaps between systems. Our own ORB3 ATE on both sequences, over several runs, is therefore stronger evidence than any citation.
- These are aligned ATEs of complete SLAM runs. None of them starts from given noisy poses.

### Gaps
- The ORB3 paper evaluates EuRoC and TUM-VI. A text search of its full text found no TUM RGB-D benchmark result ([ORB-SLAM3](https://ar5iv.labs.arxiv.org/html/2007.11898)). So there is no author-reported ORB3 RGB-D number for fr1/desk or fr3/office to cite.
- The reason for SEGS-SLAM's 5.056 on fr1/desk is not given in the paper.

## 2. Which 3DGS papers use ORB-SLAM2/3 poses for mapping, and does it render better than 3DGS's own pose optimisation?

### Takeaway
Using ORB3 as the tracker of a 3DGS system is established practice, with stated reasons of robustness, accuracy and speed. The one direct rendering comparison that matches our reference design (MonoGS supplementary 9.4) favours ORB poses on TUM and MonoGS on Replica. The authors themselves call the difference not significant.

### Cited Findings

**FOR**
- **MonoGS, supplementary 9.4: the closest precedent for our reference.** "One of the most straightforward approaches for real-time operation is to combine an existing tracking system and 3DGS. In particular, frame-based SLAM methods have been well-studied for years and is capable of providing reliable tracking. … We have run RGB-D ORB-SLAM to recover the poses and train 3DGS with the poses and sensor depth of the keyframes, equivalent to performing offline splatting. Though ORB-SLAM is best in terms of ATE (Tab.1 main), we find no significant difference across the rendering metrics (Tab.15b)." [V] — [MonoGS](https://arxiv.org/html/2312.06741)

| MonoGS Table 15 (RGB-D means) | TUM PSNR / SSIM / LPIPS | Replica PSNR / SSIM / LPIPS |
|---|---|---|
| MonoGS, w/o SH | 21.89 / 0.733 / 0.327 | 38.94 / 0.968 / 0.0703 |
| MonoGS, with SH | 24.37 / 0.804 / 0.225 | – |
| ORB + GS, w/o SH | 25.12 / 0.837 / 0.161 | 37.11 / 0.964 / 0.040 |
| ORB + GS, with SH | 25.44 / 0.842 / 0.146 | – |

- **Photo-SLAM** is implemented "making use of ORB-SLAM3, 3D Gaussian splatting, and the LibTorch framework" [V]. — [Photo-SLAM](https://arxiv.org/html/2311.16728)
- **RP-SLAM** (all [V]) — [RP-SLAM](https://arxiv.org/html/2412.09868)
  - "we use ORB-SLAM3 for camera tracking due to its robustness in multiple environments";
  - "it inherently inherits the well-established precision of ORB-SLAM3's feature-based pose estimation";
  - Table III, TUM RGB-D average: RP-SLAM 23.09 dB / 0.98 cm, Photo-SLAM 21.90 / 1.07, CaRtGS 22.11 / 0.99, MonoGS 17.95 / 1.45, SplaTAM 21.94 / 3.34.
- **SEGS-SLAM**: "ORB-SLAM3 can track camera poses and generate point cloud accurately" [V]. — [SEGS-SLAM](https://arxiv.org/html/2501.05242)
- **TAMBRIDGE** uses "an ORB visual odometry module, similar to ORB-SLAM3" for initial poses [V]. — [TAMBRIDGE](https://arxiv.org/html/2405.19614)
- NeRF side: vMAP, NGEL-SLAM and NIDS-SLAM track with ORB3; Orbeez-SLAM, NEWTON and iMODE with ORB2 [V, as described by the survey]. — [Tosi et al. survey](https://arxiv.org/html/2402.13255v1)

**AGAINST: a better pose does not guarantee a better render**
- **LGSBA** (Sensors 2025) starts from ORB-SLAM poses and refines them jointly with the Gaussians. It reports higher PSNR with *larger* pose error: average PSNR 21.75 → 23.65 dB; fr2/desk APE 0.459 → 4.169 cm with PSNR 25.40 → 26.37 dB. It states: "This inverse relationship challenges conventional assumptions that a higher pose accuracy guarantees a better reconstruction quality." [S: a second fetch could not reproduce Table 2 reliably; whether views are held out is not stated] — [LGSBA](https://www.mdpi.com/1424-8220/25/13/4151)
- On Replica, MonoGS without SH beats ORB + GS by 1.8 dB PSNR (table above) [V]. — [MonoGS](https://arxiv.org/html/2312.06741)

### Inferences
- MonoGS 9.4 supports the *design* "ORB-SLAM poses + separate 3DGS training as a reference". It does not support "ORB poses render better", because:
  - the authors say there is no significant difference;
  - the TUM gap is 3.2 dB without SH but only 1.1 dB with SH;
  - ORB + GS is offline optimisation while MonoGS is online, so pose quality and optimisation budget are mixed.
- MonoGS writes "RGB-D ORB-SLAM" without a version in 9.4. Do not cite it as ORB3.
- LGSBA scores renders in the method's own pose frame, as far as can be told. Our strict protocol (held-out views at reference poses) would punish such pose drift, so its result does not transfer directly.

### Gaps
- No paper was found that trains Splatfacto on ORB3 poses, or that compares "3DGS on ORB3 poses" with "3DGS with its own pose optimisation" under equal mapping budgets.
- MonoGS Table 16 gives a mean ATE of 1.47 cm (w/o SH) and 1.56 cm (with SH) for MonoGS but none for the ORB + GS variant.

## 3. What do surveys, benchmarks and independent re-evaluations conclude?

### Takeaway
The main survey concludes that on TUM RGB-D most radiance-field methods are below ORB2 and BAD-SLAM, and that decoupled systems with external trackers (ORB3, DROID) are among the best. Independent benchmarks agree under normal conditions (ORB3 best RGB-D method across seasons outdoors) and show ORB3 breaking down in low light, without texture, or with corrupted images and depth.

### Cited Findings

**FOR**
- **Survey "How NeRFs and 3D Gaussian Splatting are Reshaping SLAM"** (v3) [V] — [Tosi et al.](https://arxiv.org/html/2402.13255v3)
  - "In the RGB-D setting, it is evident that most methods based on radiance field representations generally exhibit lower performance compared to reference methods like BAD-SLAM and ORB-SLAM2. One notable observation, however, is that decoupled methods using external trackers such as ORB3 and DROID, along with advanced strategies such as Global BA and LC, emerge as top performers."
  - Table II averages: ORB2 1.0; NGEL-SLAM (ORB3) 1.0; Q-SLAM (DROID) 1.0; GO-SLAM 1.1; RTG-SLAM 1.1; MonoGS 1.6; GS-ICP SLAM 2.4; SplaTAM 3.3; GS-SLAM 3.7. No standalone ORB3 row was seen in its TUM table. Numbers are collected from papers.
- **"NeRF and Gaussian Splatting SLAM in the Wild"** (ROVER outdoor data, Dec 2024): an independent run of all systems [V] — [Schmidt et al.](https://arxiv.org/html/2412.03263)
  - "For RGB-D methods, ORB-SLAM3 provided the most accurate results, with a mean ATE of 0.57 m and remarkable robustness (standard deviation of 0.06 m) across all seasons."
  - Table II means (m): ORB3 0.57, GO-SLAM 0.63, Photo-SLAM 0.65, MonoGS 0.90, GS-ICP-SLAM 2.55.
  - "Traditional methods, such as ORB-SLAM3, serve as a baseline with well-established feature-based techniques."

**AGAINST**
- **Same study, lighting conditions** (Table III, RGB-D, m) [V] — [Schmidt et al.](https://arxiv.org/html/2412.03263)
  - ORB3: 0.59 by day, 5.32 at dusk, 4.99 at night, 0.72 with added light; mean 2.91.
  - Mean of MonoGS 1.51, GO-SLAM 1.43.
  - Abstract: "neural SLAM methods achieve superior robustness, particularly under challenging conditions such as low light".
- **Xu et al., Noisy-Replica benchmark** [V] — [Xu et al.](https://ar5iv.labs.arxiv.org/html/2402.08125)
  - "Most neural SLAM models typically demonstrate greater robustness to image-level perturbations than classical models."
  - ORB3 "sometimes completely loses tracking when the detection of ORB features becomes impossible in a perturbed image".
  - Clean Replica RGB-D ATE: ORB3 0.0823 m, i.e. 8.2 cm.
  - ORB3 "stops predicting on subsequent frames after losing track", so its ATE is computed on the partial trajectory.
  - In its favour: ORB3 "also demonstrates robustness in tackling high-speed scenarios".
- **Zhou et al. 2024** (Replica, ScanNet): "newer methods like NICE-SLAM and SplaTAM not only surpass older frameworks such as ORB-SLAM2 in terms of robustness but also demonstrate superior performance in dynamic and complex environments" [V, abstract]. About ORB2, and not on TUM. — [Zhou et al.](https://arxiv.org/html/2408.04268)

### Inferences
- The survey sentence is the strongest general citation, but it names **ORB2**. For ORB3 it supports only "decoupled methods with external trackers such as ORB3 are among the top performers".
- Our input images are clean and only the given poses are perturbed. The low-light and image-corruption failures therefore do not apply directly to our experiment, but they limit any general claim.

### Gaps
- No benchmark was found that ranks classical and 3DGS systems as *correctors of given noisy poses*.

## 4. Counter-evidence: where 3DGS systems beat ORB-SLAM2/3, failures, non-determinism

### Takeaway
3DGS systems beat ORB-SLAM on clean synthetic data, on wide-baseline ScanNet++ captures, on part of ScanNet, and marginally on TUM. ORB3 is also non-deterministic and its published reruns are not consistent.

### Cited Findings (all [V])

| Data | ORB-SLAM result | 3DGS result | Source |
|---|---|---|---|
| TUM fr1/desk | ORB2 1.60 | MonoGS 1.50 | [MonoGS T1](https://arxiv.org/html/2312.06741) |
| TUM, 3 sequences | ORB2 1.00 (1.60 / 0.40 / 1.00) | GSORB-SLAM 0.91 (1.48 / 0.39 / 0.88) | [GSORB-SLAM T1](https://arxiv.org/html/2410.11356) |
| TUM, 3 sequences, reruns | ORB3 2.196 (5.056 / 0.390 / 1.143) | MonoGS 1.502, RTG-SLAM 0.985 | [SEGS-SLAM T11](https://arxiv.org/html/2501.05242) |
| Replica, 8 scenes, RGB-D | ORB3 1.780 | GS-ICP 0.177, RTG 0.191, SplaTAM 0.343, MonoGS 0.565 | [SEGS-SLAM T11](https://arxiv.org/html/2501.05242) |
| Replica R2 | ORB2 "Lost" | GSORB-SLAM tracks; authors blame "a weakly textured wall" | [GSORB-SLAM T2](https://arxiv.org/html/2410.11356) |
| ScanNet++ S1 / S2 | ORB3 156.8 / 159.7 | SplaTAM 0.6 / 1.9 | [SplaTAM T1](https://arxiv.org/html/2312.02126) |
| ScanNet++ S1 / S2 | ORB2 "large trajectory error, even in the first 250 frames" | GauS-SLAM 0.42 / 0.47 | [GauS-SLAM T2](https://arxiv.org/html/2505.01934) |
| ScanNet 0059 / 0169 | ORB2 14.25 / 8.72 | GauS-SLAM 7.14 / 7.45 | [GauS-SLAM T2](https://arxiv.org/html/2505.01934) |
| ScanNet, 6 scenes | ORB3 avg 18.2 (67.68 on 0181, otherwise 7.1–9.6) | SplaTAM 11.9, Gaussian-SLAM 15.4 | [Dual Covariance T IV](https://arxiv.org/html/2609.25746) |
| TUM structure without texture | ORB3 fails (X) on both | Dual Covariance 1.86 / 4.93 | [Dual Covariance T III](https://arxiv.org/html/2609.25746) |

- SplaTAM on ScanNet++: "the texture-less ScanNet++ scans cause the tracking to re-initialize multiple times due to the lack of features". The cause is also "the very large displacement between contiguous cameras". — [SplaTAM](https://arxiv.org/html/2312.02126)
- **Non-determinism**
  - ORB2 authors: "In order to account for the non-deterministic nature of the multi-threading system, we run each sequence 5 times and show median results". — [ORB-SLAM2](https://ar5iv.labs.arxiv.org/html/1610.06475)
  - ORB3 authors report the "median after 10 executions" on EuRoC. — [ORB-SLAM3](https://ar5iv.labs.arxiv.org/html/2007.11898)
  - Photo-SLAM averages five runs "to lower the effect of the nondeterministic nature of multi-threading and machine-learning systems". — [Photo-SLAM](https://arxiv.org/html/2311.16728)
  - Three identical ORB3 runs: ATE within 1.7 % on fr1/room at full resolution, but 14 % on fr2/desk at quarter resolution, "where one of the three runs lost tracking and opened a second map". — [Pi 5 benchmark](https://arxiv.org/html/2611.16472)
- **Coverage must be reported.** "Runs that lose tracking appear both faster and more accurate, so these metrics must be read with tracking coverage." Full-resolution ORB3 kept 571 poses on fr1/desk in that study and met its ≥ 95 % coverage criterion. — [Pi 5 benchmark](https://arxiv.org/html/2611.16472)
- **Motion blur.** MBA-SLAM claims to outperform NeRF- and 3DGS-based SLAM on blurred data, and SplaTAM admits "some sensitivity to motion blur, large depth noise, and aggressive rotation". So blur hurts photometric 3DGS trackers too. — [MBA-SLAM](https://arxiv.org/html/2411.08279), [SplaTAM](https://arxiv.org/html/2312.02126)

### Inferences
- The systems that beat ORB2 on the TUM average (GSORB-SLAM), or beat ORB3 in reruns on all three sequences (RTG-SLAM), themselves use ORB features or an ORB-SLAM2-style back end. "Feature-based geometry helps" survives; "ORB-SLAM3 is the most accurate" does not.
- The failure cases (no texture, very wide baselines, darkness) are not the conditions of fr1/desk or fr3/office.

### Gaps
- I could not extract an ORB3 row from MBA-SLAM, and found no mention of ORB-SLAM in the text of Deblur-SLAM (arXiv 2503.12572). No table was found that isolates ORB3 under motion blur.

## 5. Precedent: an external re-estimation as baseline when poses are given but noisy

### Takeaway
There is good precedent for a prior-free re-estimation (GLOMAP, COLMAP, another odometry system, MonoGS) next to methods that use the given noisy poses. No paper was found that uses **ORB-SLAM3** in exactly this role. The best model for wording is the "prior-free anchor" of arXiv 2608.21008.

### Cited Findings (all [V])
- **Triangulation-free BA from coarse priors (2608.21008, 2026): best match in task and wording.** ARKit priors are given and are also perturbed. — [2608.21008](https://arxiv.org/html/2608.21008)
  - "A prior-free anchor completes the picture… GLOMAP, run on the same feature databases without the priors, registers every frame on all 18 scenes".
  - "Prior-free global SfM is thus a strong fallback when no prior exists, but on this benchmark it does not reach the prior-seeded band, and its reconstruction lives in an arbitrary similarity frame that must be aligned to be metric at all."
  - Table 1, MobileBrick (degrees / mm): ARKit prior 0.46 / 1.90; GLOMAP prior-free 0.61 / 2.96; COLMAP BA from prior 0.218 / 1.50; ours 0.246 / 1.61.
  - Table 4, 3DGS trained with "poses held fixed" and identical settings per pose source, held-out PSNR: ARKit prior 16.55, ours 17.48, COLMAP BA from prior 17.71, ground truth 18.29. **This is the design of our map comparison.**
  - It also tests correlated drift: "a per-frame random walk of equal mean magnitude, the correlated-drift structure of real odometry error"; "Smooth error fields are easier to escape than independent ones".
  - Warning: "Held-out rendering scores internal consistency rather than placement in the ground-truth frame."
- **LiDAR-inertial priors + COLMAP (2511.06765).** Table II compares poses from "R3LIVE, a representative LiDAR-IMU-Camera odometry system", with 3DGS on top (25.29 dB), plain COLMAP (26.87), no pose refinement (24.13) and the authors' method (27.24) on HKU. COLMAP "fails entirely" on the texture-poor QY data. — [2511.06765](https://arxiv.org/html/2511.06765)
- **SLAM&Render (2504.13713).** Robot kinematic poses are given. Table VII compares default MonoGS, which ignores them, with kinematics alone and with MonoGS seeded by kinematics. Setup-1 natural/train: 3.3 / 0.5 / 2.0 cm. An image-only system is the reference for the value of given poses. — [SLAM&Render](https://arxiv.org/html/2504.13713)
- **LoBE-GS (2510.01767), Appendix G.** Dataset poses from GPS/IMU are noisy. The authors "re-estimate all camera parameters offline with COLMAP prior to training and hold them fixed throughout optimization… this yields consistent gains over the released parameters, indicating that pose quality remains a bottleneck at this scale." — [LoBE-GS](https://arxiv.org/html/2510.01767)
- **3R-GS (2504.04294).** Baseline 3DGS gets the *same* imperfect MASt3R-SfM poses with gsplat's pose optimisation turned on, "to ensure fair comparison". — [3R-GS](https://arxiv.org/html/2504.04294)

### Inferences
- The usual comparison set has three parts: (a) the uncorrected input, (b) a method that starts from the same input poses, (c) a prior-free re-estimation as an anchor. ORB3 covers only (c). A reviewer may ask for (b), and 3R-GS names a cheap candidate: 3DGS with its built-in pose optimisation started from the same perturbed poses.
- 2608.21008 labels its row "prior-free", which keeps the difference in inputs visible to the reader. We should do the same.

### Gaps
- No paper was found with ORB-SLAM3 as the prior-free anchor for given noisy poses. This would be our own transfer of the GLOMAP/COLMAP precedent to an RGB-D video.

## 6. Which wording is defensible, and which is not?

### Takeaway
Describe ORB-SLAM3 as an external reference that shows what the video alone allows, disclose the different input, and report our own measured ORB3 error. Do not claim superiority over 3DGS-based pose optimisation.

### Cited Findings
- Reference role and disclosure: "prior-free anchor", run "without the priors". — [2608.21008](https://arxiv.org/html/2608.21008)
- Same construction on TUM RGB-D: ORB-SLAM poses, then separate 3DGS training. — [MonoGS 9.4](https://arxiv.org/html/2312.06741)
- Common practice: ORB3 as the tracker of 3DGS systems. — [Photo-SLAM](https://arxiv.org/html/2311.16728), [RP-SLAM](https://arxiv.org/html/2412.09868)
- General standing of external trackers. — [Tosi et al.](https://arxiv.org/html/2402.13255v3)

### Inferences

**Supported wording**
1. "ORB-SLAM3 serves as an external reference. It ignores the perturbed input poses and estimates the trajectory again from the full RGB-D video, so it solves a different problem and is not a competing correction method."
2. "Established 3DGS systems such as Photo-SLAM and RP-SLAM build on ORB-SLAM3 for tracking, and Matsuki et al. already trained 3DGS on fixed ORB-SLAM poses as a comparison on TUM RGB-D."
3. "A survey of radiance-field SLAM finds that most such methods track less accurately than ORB-SLAM2 on TUM RGB-D and that systems with external trackers such as ORB-SLAM3 are among the best." (Keep both version names.)
4. "The reference indicates the accuracy reachable from the images and depth alone, without the given poses." (Not an upper bound: MonoGS and GSORB-SLAM report lower errors on fr1/desk.)
5. If a correction result is better than ORB3: "reaches or exceeds the error of an independent RGB-D SLAM run", with the note that the inputs differ.

**Not supported**
1. "ORB-SLAM3 is more accurate than 3DGS-based pose correction." On fr1/desk every ORB3 value found is worse than MonoGS, and no paper compares ORB3 with *correction* methods.
2. "ORB-SLAM3 reaches 1.6 cm and 1.0 cm on fr1/desk and fr3/office." These are ORB2 numbers.
3. "ORB-SLAM3 is an upper bound", "the best achievable" or "state of the art on these sequences".
4. "More accurate ORB-SLAM poses give better 3DGS renderings." MonoGS reports no significant difference and LGSBA the opposite trend.
5. "Our method outperforms ORB-SLAM3" without saying that ours receives the input poses and ORB3 does not.
6. "Following common practice in pose refinement, we use ORB-SLAM3 as the baseline." The precedents use GLOMAP, COLMAP or other systems.

**What would make the choice robust**
- Report our own ORB3 ATE, coverage and number of maps for both sequences over several runs (median), because the published fr1/desk values span 1.72–5.06 cm.
- Say how the ORB3 trajectory is placed in the input frame and that no reference poses are used for it. The papers above align to ground truth; under our protocol the placement error is part of the score.
- Note that ORB3 sees the full 30 Hz video while the correction may see fewer frames. This is an advantage for the reference.
- Since ORB3 ignores the input poses, its result is the same for jitter, heading drift and translation drift, apart from placement and run-to-run variation. It is one constant line per scene, not a method that reacts to the degradation.
- A method that starts from the same perturbed poses (3DGS with built-in pose optimisation, as in 3R-GS) answers a question ORB3 cannot. The literature favours having both, with ORB3 as the anchor.

### Gaps
- No source was found that explicitly argues for ORB-SLAM3 *instead of* a 3DGS-based correction method. The justification has to be argued from the points above, not cited as a finding.
