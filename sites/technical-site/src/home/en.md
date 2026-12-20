# VAMR experiment records

VAMR studies how 3D Gaussian Splatting (3DGS) reacts to the errors of mobile sensing (pose jitter and drift,
exposure changes, motion blur) on RGB-D sequences, and tests one lightweight correction. This site collects the
documents of its sub-experiments. Each sub-experiment was run on one RTX 4060 Ti 16 GB (WP2 v2 also used two
GPUs of an RTX 4090 host; WP2 on Replica ran only on those two; WP4 trained only on the RTX 4060 Ti, but its baselines are WP2 v2 checkpoints, most of them trained on the RTX 4090 host); its English documents were written on the GPU host and are mirrored into the project repository. The Chinese pages are translations,
and the English text is authoritative.

## Sub-experiments

| | Official 3DGS | Nerfstudio splatfacto | WP1 TUM RGB-D baseline | WP2 v2 degradations | WP2 on Replica | WP4 correction (round 1) | WP4 pose refinement (round 2) | WP4 direct rendering (round 3) |
|---|---|---|---|---|---| --- | --- | --- |
| Question | Does the unmodified official 3DGS code run and reproduce on this GPU? | How does nerfstudio's 3DGS (`splatfacto`) compare with official 3DGS under one evaluation protocol? | What do RGB-only and RGB + sensor-depth baselines give on a calibrated RGB-D sequence, under a fixed split and fixed metrics that WP2–WP4 reuse? | How much corruption of the training frames (pose jitter and drift, motion blur, exposure, noise, dropped frames) does a `splatfacto` map tolerate, with fixed poses and with pose optimisation? | Do the WP2 v2 effects on TUM still appear on synthetic Replica scenes with exact poses, rendered depth and images without blur or exposure changes? | Does one lightweight correction (per-frame pose correction with a higher learning rate plus a per-frame linear exposure gain) reduce the WP2 v2 losses, without side effects, and at what cost? | Where does round 1's image gain come from, and can the pose update be made more faithful (separate rotation and translation learning rates, a single-pair epipolar loss)? | After the map is delivered, a query is rendered directly at its given test pose, with no alignment to the reference trajectory: can the map's global offset be estimated without the reference trajectory, is geometric correction before mapping better than photometric joint optimisation, and does locking a correct first frame help? |
| Implementation | graphdeco-inria official code, commit `54c035f` | nerfstudio v1.1.5 + gsplat 1.4.0 | nerfstudio v1.1.5 + gsplat 1.4.0, plus our plugin `splatfacto-depth-wp1` | nerfstudio v1.1.5 (commit `6b60855`, unmodified) + gsplat 1.4.0; arms `fixed` and `so3` (`SO3xR3`) | the same as WP2 v2 (env used read-only) | the WP2 v2 environment (nerfstudio v1.1.5 + gsplat 1.4.0, read-only) plus the WP4 correction code; baselines `fixed` and `so3` are WP2 v2 runs, re-scored | the WP2 v2 environment (read-only) plus round 1's code with additions; reference `H` = round 1's `so3hi_exp_linear`; pose learning-rate variants `L`, `S`, `D` and, for each, a version with a SIFT single-pair epipolar loss (`HE`, `LE`, `SE`, `DE`) | the WP2 v2 environment (read-only) plus round 2's code with additions; `Frozen` maps with the noisy input poses, `NF` (= round 2's `H`) optimises the cameras photometrically, `Robust` solves a pose graph (SIFT + depth + 3D RANSAC) before mapping and then freezes the cameras; GT-free whole-map transforms `T` (translation) and `R` (rigid) |
| Data | Tanks&Temples *truck*, 251 images at 979×546, 219 train / 32 test | the same images and the same 32 test views | TUM RGB-D fr3/long_office_household, 249 frames at 640×480, 217 train / 32 test | TUM RGB-D fr1/desk, 287 frames, 215 / 36 / 36 (train / val / test, undistorted to 639×479), and fr3/long_office_household, 249 frames, 186 / 31 / 32 | Replica `room0` and `office0` (NICE-SLAM rendering, 1200×680), 200 frames each, 150 / 25 / 25 | the WP2 v2 conditions on fr1/desk and fr3/long_office_household, only the 1–3 levels per kind next to WP2's critical points; validation views only | WP2 v2 conditions Clean, Rotation L5, Translation L5, Scale L4, Yaw L4 and Exposure L5 on fr1/desk and fr3/long_office_household; every decision on validation views (fr1 36, fr3 31); test views (fr1 36, fr3 32) scored once at the end | TUM RGB-D fr1/desk (215 / 36 / 36) and fr3/long_office_household (186 / 31 / 32); experiment 1: Clean, Rotation L5, Translation L5, Scale L4, Yaw L4, Exposure L5; main experiment: Clean, Rotation L5, Translation L5, Mixed; every decision on validation views; test scored once at the end |
| Main run | `E0_truck_default` | `N0_truck_default` (plus the rerun `N0b_truck_rerun` and the camera-optimization run `N2_truck_camopt`) | `B0_A` (plus the rerun `B0b_A` and the depth-supervised run `B1_A`) | **406** counted runs: 8 kinds × 6 coarse levels × 2 repeats per scene, one densify round, `so3` pairs for 4 pose kinds, fr1 joint pairs | **164** runs: 4 kinds × fr3's 6 levels × 2 repeats per scene, `so3` pairs for the 2 pose kinds, 20 clean references; fine round (plan revision V2): **62** runs at 15 smaller levels, `fixed` arm only | **240** runs, all ok: 120 trainings of the main method `so3hi_exp_linear` and the ablations `so3hi`, `exp_linear`, `so3hi_exp_blur`, plus 120 re-scores of WP2 runs; 17 cells, 2 seeds (k0, k1) | **44** screening trainings (fr1, seed k0), **56** re-scores of existing models (experiment 1), **72** confirmation trainings (fr1 and fr3, seeds k1 and k2); test scored once on the 172 models | **72** re-scored round-2 models (experiment 1, no training), **84** main-experiment trainings (seeds k3–k5, 12 of them optional controls), **48** experiment-2 trainings; added analysis O12 re-scores the 72 core models; network stage 3b not run; test scored once (280 jobs) |
| Documents | [Overview](3dgs/README.md), [Results](3dgs/docs/results.md) | [Overview](nerfstudio/README.md), [Results](nerfstudio/docs/results.md) | [Overview](wp1/README.md), [Data](wp1/docs/data.md), [Evaluation](wp1/docs/evaluation.md), [Results](wp1/docs/results.md) | [Overview](wp2v2/README.md), [Data](wp2v2/docs/data.md), [Evaluation](wp2v2/docs/evaluation.md), [Results](wp2v2/docs/results.md), [Discussion](wp2v2/docs/discussion.md) | [Overview](wp2replica/README.md), [Data](wp2replica/docs/data.md), [Evaluation](wp2replica/docs/evaluation.md), [Results](wp2replica/docs/results.md), [Discussion](wp2replica/docs/discussion.md) | [Results](wp4/docs/results.md) | [Results](wp4v2/docs/results.md) | [Results](wp4v3/docs/results.md) |

## Main numbers on *truck*

Same 32 test views, the official 3DGS `metrics.py` (LPIPS with VGG), the same ground-truth (GT) pixels. One run
per configuration.

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | Final Gaussians | Training peak memory (nvidia-smi) |
|---|---|---|---|---|---|
| E0, official 3DGS | 25.4392 | 0.88076 | 0.14329 | 2,050,685 | 8005 MiB |
| N0, nerfstudio splatfacto | 25.4301 | 0.87485 | 0.15744 | 572,691 | 2121 MiB |

- The 3DGS paper reports 25.187 / 0.879 / 0.148 on *truck* ([official 3DGS results §3](3dgs/docs/results.md#3-comparison-with-the-paper)).
- PSNR of the two implementations is on par: the difference is smaller than one same-seed rerun difference and
  changes sign with the JPEG decoder used for the GT. SSIM and LPIPS are slightly worse for splatfacto, consistently.
  No cause is assigned ([nerfstudio results §1](nerfstudio/docs/results.md#1-summary)).
- Training time and memory were measured under different conditions; only their direction is compared
  ([nerfstudio results §5](nerfstudio/docs/results.md#5-time-memory-and-gaussian-count)).

## Main numbers on TUM RGB-D (WP1)

32 test views of split A, the official 3DGS `metrics.py` (LPIPS with VGG) on lossless PNGs; depth is the rendered
expected depth against the Xtion sensor depth of the test frames, in metres. One run per configuration, plus one
same-seed rerun of B0.

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | Depth L1 (m) ↓ | Training wall time | Final Gaussians |
|---|---|---|---|---|---|---|
| B0, RGB only | 23.349 | 0.7980 | 0.2415 | 0.1258 | 526.6 s | 233,362 |
| B0b, B0 again (same seed) | 23.309 | 0.7984 | 0.2411 | 0.1230 | 528.1 s | 233,899 |
| B1, RGB + sensor-depth L1 | 23.316 | 0.7999 | 0.2404 | 0.0441 | 568.4 s | 242,019 |

- The rerun B0b differs from B0 by −0.041 dB in PSNR; this one rerun difference is not a variance. B1 − B0 in
  PSNR (−0.033 dB) is smaller in magnitude than it ([WP1 results §1](wp1/docs/results.md#1-rendering-main-table-unified-evaluation)).
- B1 is supervised with sensor depth, the same kind of signal its depth number is compared against, so its lower
  depth L1 is described only, not read as more accurate geometry ([WP1 results §2](wp1/docs/results.md#2-depth-test-frames-only-metres)).
- Status: all must-run runs and checks passed; an experiment audit ended with WARN after wording fixes. Still
  open: the environment, training and discussion documents, a fresh-agent reproduction and the optional split-B
  run ([WP1 overview](wp1/README.md#status)).

## Main numbers of WP2 v2 (validation)

Two TUM RGB-D scenes, eight single degradations of the training frames at increasing strength, 2 repeats per level;
a repeat is scored against 5 clean references. The test split, scored with the validation thresholds unchanged,
mostly agrees ([WP2 v2 results](wp2v2/docs/results.md)).

- For the `fixed` pose kinds, the onset of criterion (a) (SSIM view retention) lies at or near the smallest level; for
  these kinds (a) marks a detectable change of the reconstruction. The PSNR −1 dB point (b) of the `fixed` arm lies at fr1 `pose_rot` 0.488°,
  `pose_trans` 0.638 cm and fr3 `pose_rot` 0.291°, `pose_trans` 0.746 cm ([WP2 v2 overview §1](wp2v2/README.md#1-main-results-in-a-few-lines)).
- Collapse of the `fixed` arm on fr1, e.g. `pose_rot` 1.8°, `pose_trans` 1.74 cm, `noise` 13.9 DN, `stride` 4;
  `blur` has no collapse on either scene.
- With pose optimisation (`so3`) the fr1 validation PSNR loss stays below 1 dB up to 1.8° and 1.74 cm, where `fixed`
  loses 4.478 dB and 2.562 dB; the `so3` clean references are themselves lower (PSNR 19.217 vs 22.375 dB), and every
  `so3` difference is against them ([WP2 v2 results §6](wp2v2/docs/results.md#6-pose-optimisation-so3-versus-fixed-poses)).
- fr1 joint degradations: no interaction detected in any of the 12 cells; the cells cover only weak pose errors.
  Limitations: [WP2 v2 discussion](wp2v2/docs/discussion.md).

## Main numbers of WP2 on Replica (validation)

Two Replica scenes, the four degradations `pose_rot`, `pose_trans`, `blur` and `exposure` at fr3's levels, 2 repeats per
level, side by side with WP2 v2. Replica and TUM differ in many ways at the same time, so no difference is attributed
to a single TUM property ([WP2 on Replica results](wp2replica/docs/results.md)).

- Clean validation PSNR of the `fixed` arm: room0 38.668 dB and office0 44.781 dB, against fr3 23.379 dB and fr1
  22.375 dB.
- PSNR −1 dB point (b) of the `fixed` arm: `pose_rot` 0.0169° (room0) and 0.0238° (office0), `pose_trans` 0.0785 cm
  and 0.106 cm; on fr3's coarse grid most Replica (a) onsets lie at or below the smallest level
  ([WP2 on Replica overview §1](wp2replica/README.md#1-main-results-in-a-few-lines)).
- Fine round (plan revision V2, decided after the coarse validation and test results had been seen; test secondary):
  15 smaller levels for the `fixed` arm, 60 runs plus 2 clean control runs. On the merged validation grid every `fixed`
  (a) cell has an onset interval, e.g. `pose_rot` (0.00308, 0.00638]° (room0) and (0.00638, 0.0132]° (office0)
  ([WP2 on Replica results §11](wp2replica/docs/results.md#11-fine-round-plan-revision-v2)).
- `so3` clean references (exact input poses): ATE after optimisation 0.296 cm (room0) and 0.146 cm (office0).
- Blur crosses 1 dB at 0.00649 s (room0) and 0.00808 s (office0) on a nominal 30 Hz time base (an assumption);
  on fr3 and fr1 1 dB is not exceeded up to the largest level. Limitations and both plan revisions (the data route,
  accepted by the user; the fine round): [WP2 on Replica discussion](wp2replica/docs/discussion.md).

## Main numbers of WP4 round 1 (validation)

Main score: localw PSNR, the held-out view's pose registered with the corrections of about 5 neighbouring training
frames. The decision rules were fixed before any result: a method beats another if it leads by ≥ 0.2 dB in every
(scene, seed) and in both scenes; ties go to the method with the fewest parameters
([WP4 results §2](wp4/docs/results.md#2-winner-per-degradation-and-level-localw)).

- The main method `so3hi_exp_linear` (so3hi+exp) is the clear winner in 12 of the 17 cells and the best-scoring
  method in all 17; the other 5 cells are ties, which go to the method of the tie with the fewest parameters. Gain over `fixed`: clean +1.09 dB,
  `pose_rot` L5 +7.74 dB, `pose_trans` L5 +8.19 dB, `exposure` L5 +4.24 dB.
- No side effects: no method is more than 0.1 dB below `fixed` on clean or on a degradation it does not target.
  Drift: map better, trajectory worse; the main method's ATE is above `fixed`'s in all four drift cells
  ([WP4 results §4](wp4/docs/results.md#4-collapse-side-effects-drift)).
- Cost: the main method takes 10.5 min per training against 10.3 min for `fixed`, with 7 extra parameters per frame.
  The motion-blur model takes 1.92× the main method's training time (the plan assumed 1.5×); it removes most of the
  LPIPS loss at the blur levels (−0.037 at L6) but lowers localw PSNR
  ([WP4 results §6](wp4/docs/results.md#6-blur-lpips-sharpest-third-of-the-views),
  [§8](wp4/docs/results.md#8-cost)).
- Limits: only the levels next to WP2's critical points, two seeds, validation only; the same seed trained on the
  two hosts differs by about 0.1–0.15 dB, so differences below about 0.3 dB can partly come from the host. A third
  seed (stage E) is not run yet ([WP4 results §10](wp4/docs/results.md#10-limitations)); round 2 is summarised below.

## Main numbers of WP4 round 2 (validation)

Pose refinement on top of round 1's main method `H`. Every choice was made on validation with rules frozen before the
runs; screening used one scene (fr1) and one seed (k0), so its single values have no interval
([WP4 round 2 results §0](wp4v2/docs/results.md#0-summary)).

- Where `H`'s image gain comes from (experiment 1, the 24 round-1 `H` models): mostly from registering the held-out
  view locally. That part is +3.70 to +5.99 dB, the exposure part only +0.45 to +1.08 dB. With one global pose plus
  exposure, `H` is below `fixed` on Clean (−2.70 dB), Scale L4 and Yaw L4, and above it on Rotation L5 (+1.86 dB) and
  Translation L5 (+3.44 dB) ([§2](wp4v2/docs/results.md#2-q1--scoring-decomposition-experiment-1)).
- Wrong translation for a rotation error (experiment 2, fr1 Rotation L5, one seed): the input camera centres are exact,
  yet `H` moves them by 6.05 cm on average and ends at ATE 5.68 cm. `S` (translation learning rate 1e-4) keeps them
  closer (ATE 1.39 cm) but loses the translation recovery on Translation L5 (5.62 cm against `H`'s 1.73 cm)
  ([§3](wp4v2/docs/results.md#3-q2--rotationtranslation-learning-rates-and-dof-diagnostics-experiment-2)).
- Single-pair epipolar loss (experiment 3): on Rotation L5 it lowers ATE for `H` (−0.621 cm) and `D` (−0.743 cm); on
  the other conditions it changes ATE by less than 0.06 cm. It is scale-invariant, so it cannot recover true scale
  ([§4](wp4v2/docs/results.md#4-q3--single-pair-epipolar-loss-experiment-3)).
- Selection and confirmation: the frozen screening rules select `HE` (`H` plus the epipolar loss), the only method
  that passes rule 1. Cross-scene confirmation in 4 (scene, seed) pairs: **not confirmed**. `HE` lowers the Rotation L5
  ATE by at least 0.2 cm only in fr1 k1 (−0.314 cm) and fr3 k2 (−0.557 cm), not in fr1 k2 (−0.023 cm) and fr3 k1
  (+0.010 cm). Extra training cost +9.0 % (fr1) and +8.8 % (fr3) ([§5](wp4v2/docs/results.md#5-q4--selection-and-cross-scene-confirmation)).
- Negative result (rule 5): no pose-refinement strategy of this round is selected for mapping. Test (172 models) was
  scored once after all validation decisions; it is report only and is not used to choose again
  ([§6](wp4v2/docs/results.md#6-test-report-only)).
- Limits: screening on one scene and one seed; same-seed reruns differ by amounts comparable with the 0.2 cm and
  0.2 dB thresholds of the rules ([§10](wp4v2/docs/results.md#10-limitations)).

## Main numbers of WP4 round 3 (validation)

Direct rendering: after delivery, each query is rendered at its original test pose; the scorer fits no alignment to the
reference trajectory and places no view locally, and exposure is neutral, so every correction must happen before
delivery. Every decision was taken on validation with rules frozen before the runs. A comparison *holds* when every
paired difference of both scenes has the same sign and each scene median reaches 0.3 dB (PSNR) or 0.3 cm
([WP4 round 3 results §0](wp4v3/docs/results.md#0-overview)).

- Experiment 1 (the 72 round-2 models, no training): the trained maps sit offset as a whole, by 1.37 to 3.23 cm for the
  GT-free translation, and by 1.37 to 1.71 cm even on Clean, where the input is exact. A rigid transform fitted without
  GT between the trained and the noisy input cameras raises in-place PSNR, e.g. Clean +2.15 / +2.11 dB (fr1 / fr3), so
  gate G1 = true. Where the input itself is biased (Translation, Scale, Yaw) it can only return the map to the input
  coordinate frame (R − P00 down to −2.09 dB on fr1 Scale L4)
  ([§2](wp4v3/docs/results.md#2-q1--experiment-1-can-the-global-map-offset-be-estimated-without-the-reference-trajectory)).
- Main experiment (`Frozen` / `NF` / `Robust`, rendered in place): `Robust` beats `NF` in all four conditions (PSNR holds,
  +1.476 to +3.528 dB) and beats `Frozen` on Rotation L5, Translation L5 and Mixed (+0.899 to +4.053 dB), but loses to
  `Frozen` on Clean, where the input poses are exact (−3.142 / −2.588 dB). G2 = true only through Clean, so the network
  stage 3b was not run and Q4 has no answer in this round
  ([§3](wp4v3/docs/results.md#3-q2--main-experiment-3a-geometric-correction-before-mapping-vs-photometric-joint-optimisation)).
- Added analysis O12 (report only): once `NF` gets the same kind of GT-free whole-map transform (NF∘R), `Robust` stays
  better only on Rotation L5 (NF∘R − Robust −2.413 / −1.507 dB, holds); NF∘R is better on Clean on validation
  (+0.897 / +0.616 dB) but within noise on test; Translation L5 and Mixed are unstable. This qualifies the main result;
  the frozen verdicts stand ([§4](wp4v3/docs/results.md#4-added-analysis-o12-nf-and-robust-with-a-gt-free-whole-map-transform-report-only)).
- Experiment 2 (first frame locked, CL − CF): a small image gain (PSNR holds on Clean +0.409 / +0.526 dB and on
  Rotation L5 +0.409 / +0.335 dB), no stable gain for the trajectory of the later frames, and RPE does not decrease; the
  conclusion is limited to a coordinate fix. Every CL, CF and NF run keeps a common shift of 1.22 to 4.18 cm, locked or
  not ([§5](wp4v3/docs/results.md#5-q3--experiment-2-locking-a-correct-first-frame)).
- Test (scored once, report only): all 52 comparisons that hold on validation keep their sign on test, 4 image verdicts
  become weaker, and no verdict changes ([§7](wp4v3/docs/results.md#7-test-scored-once-report-only)). Cost: 20.58 h of
  GPU time against a ceiling of 32 h; `Robust` adds a CPU solve of about 68 s per run
  ([§8](wp4v3/docs/results.md#8-cost)).
- Limits: two scenes and three seeds per new cell; `Robust` has no loop closure; without GT a map can only be returned to
  the input coordinate frame. The experiment audit ended with WARN; no number or verdict changed
  ([§10](wp4v3/docs/results.md#10-limitations)).

## How to read these pages

- Every number comes from a real run, and every table in the documents names the raw file it comes from.
- Each sub-experiment states what was official, what we changed and what was only observed; untested reasons
  are marked as such.
- The figure pages collect each sub-experiment's result figures with their captions.
