# Experiment Plan — WP4 v2: pose refinement (frozen)

**Status**: FROZEN 2026-12-14 (s01), before any WP4 v2 result. A change to any value below is a plan revision and needs
the user (root rule + `../CLAUDE.md` extra rules). Every open item of `../REQUIREMENTS.md` §4 has one row in
[DECISIONS.md](DECISIONS.md) (value, reason, source line); this file is the executable plan, the run list is
[EXPERIMENT_TRACKER.md](EXPERIMENT_TRACKER.md).
**Source (fixed)**: `../../WP4_V2/WP4_Pose_Refinement_Experiments.md` (222 lines; cited as `:N`). Round-1 code facts:
[SOURCE_FACTS.md](SOURCE_FACTS.md) (cited as `SF §N`). Reuse inventory: `../data/reuse_inventory.tsv`.
**Nature**: method study of one lightweight correction with a fixed design. The experiments, seeds (k0 screening; k1, k2
confirmation), ablations and selection rules come from the source. This plan adds no claim, seed, ablation or tuning;
the only data-driven number is λ, set once by the source's own rule (:147).
**Problem** (:3): when camera position, orientation or exposure are wrong, how does 3DGS recover rendering quality while
recovering the camera trajectory as faithfully as possible?
**Method thesis** (source, not ours): round-1 H (`so3hi_exp_linear`) gains image quality partly through local registration
and exposure compensation and may trade wrong translation for rotation; separate rotation/translation learning rates and a
single-pair epipolar loss may make the pose update more faithful without losing image quality.

## 1. Questions the source asks (no new claims)

| ID | Question (source) | Minimum evidence the source asks for | Block |
|---|---|---|---|
| Q1 | How much of H's image gain depends on local registration or exposure compensation? (:9, :41) | four-cell table on 24 reused H models; three negative controls; recompute ≤ 0.02 dB (:58-72) | E1 |
| Q2 | With rotation-only input error, does the optimiser compensate with wrong translation? (:10, :76) | LR ablation H/L/S/D on the core five; 4 DOF diagnostics with camera exports (:80-106) | E2 |
| Q3 | Does a single-pair epipolar term make orientation and position more accurate while keeping image quality? (:11, :110) | paired X vs X+E for X ∈ {H, L, S, D}; scale negative control; epipolar figures (:151-162) | E3 |
| Q4 | Which method, if any, is usable for mapping? (:191) | frozen §5.3 rules on screening; cross-scene confirmation only with a qualified candidate (:176, :193-199) | SEL, CONF |

Anti-claims the source itself rules out (kept, not added): exposure learning counted as pose gain (:178); map learning
mistaken for a translation contribution (:102); "the epipolar term recovers true scale" (:160); test-set re-selection
(:199); many correlated video frames used as independent repeats (:197).

## 2. Fixed settings

### 2.1 Data and conditions (:19-30; SF §6)
TUM fr1/desk and fr3/long_office_household with WP2 v2's fixed split and normalisation (fr1 215/36/36, fr3 186/31/32
train/val/test; `split.json` + `split.lock.json`). Only training frames change. Inputs are WP2's condition folders (read
only; linked as in round 1, `F/formal.py:286-319`).

| Condition | fr1 folder | fr3 folder | Level | Used in |
|---|---|---|---|---|
| Clean | `fr1_clean` | `fr3_clean` | — | screening, E1, CONF |
| Rotation L5 | `fr1_pose_rot_7p34deg_k<k>` | `fr3_pose_rot_4p44deg_k<k>` | 7.34° / 4.44° | screening, E1, CONF |
| Translation L5 | `fr1_pose_trans_7p46cm_k<k>` | `fr3_pose_trans_12p6cm_k<k>` | 7.46 / 12.6 cm | screening, E1, CONF |
| Scale L4 | `fr1_drift_scale_1p62pct` | `fr3_drift_scale_1p15pct` | 1.62 / 1.15 % | screening, E1, CONF |
| Yaw L4 | `fr1_drift_yaw_0p165degpm` | `fr3_drift_yaw_0p0981degpm` | 0.165 / 0.0981 °/m | screening, E1, CONF |
| Exposure L5 | `fr1_exposure_1p27ev_k<k>` | `fr3_exposure_1p19ev_k<k>` | 1.27 / 1.19 EV (SD of log2 gain) | E1, CONF |

Core five = the first five rows (:30). The exposure list per scene and k is WP2's `pert.npz` `exposure__g` of that
folder (C1). Each run records the measured perturbation of its input (C2): RMS of the per-frame rotation angle of
`R_Qᵀ R_in` (°) and RMS of `‖C_in − C_Q‖` (cm), no alignment, plus round-1's aligned `trajectory.before`. k2 folders of
the random kinds do not exist; they are built only for confirmation (§4.5, C3).

### 2.2 Methods (:34-35, :82-87, :93-98, :151)
All new runs use the v2 bundle (built in s02 under tool `wp4v2/code/`, own name, `CODE_VERSION.txt`, MANIFEST, on
`PYTHONPATH`), env `nerfstudio_wp2` read-only, nerfstudio 1.1.5 `6b60855`, gsplat 1.4.0, 30000 steps, seeds
`--machine.seed k` and `--pipeline.datamanager.train-cameras-sampling-seed k` (SF §7), the condition's own `sparse_pc.ply`
(shared by all methods and seeds of a condition folder), stock splatfacto Gaussian settings (SF §2).

| Key | Pose correction | Rot lr₀ / trans lr₀ | Schedule (both pose groups) | Exposure | Epipolar term |
|---|---|---|---|---|---|
| `fixed` | none | — | — | none | — |
| `H` | SO3xR3, rotation `[N,3]` and translation `[N,3]` in two groups | 1e-3 / 1e-3 | warm-up 1000 steps (cosine from 0), log-linear decay to `lr_final = 5e-4·lr₀` at step 30000 | `exp_linear` | off |
| `L` | same | 1e-4 / 1e-4 | same relative curve | `exp_linear` | off |
| `S` | same | 1e-3 / 1e-4 | same relative curve | `exp_linear` | off |
| `D` | same | 1e-3 / 1e-3 | H's curve × `m_D(p)` (below) | `exp_linear` | off |
| `HE`, `LE`, `SE`, `DE` | as H, L, S, D | as H, L, S, D | as H, L, S, D | `exp_linear` | on (§3.3) |
| `DOFrot` | rotation group only; translation fixed at 0, not a parameter, not in the optimizer | 1e-3 / — | H's curve | `exp_linear` | off |
| `DOFtrans` | translation group only; rotation fixed at 0, not in the optimizer | — / 1e-3 | H's curve | `exp_linear` | off |

- `exp_linear` everywhere = round 1 (SF §3): one natural-log gain per training image in linear light, init 0, Adam lr
  5e-3 → 5e-4 (no warm-up), regulariser `(mean a)²` weight 1.0.
- Pose regulariser, identical in every method and DOF run: stock `1e-2·mean‖t‖ + 1e-3·mean‖r‖` (t in scene units, r in
  rad; for DOF runs the closed part is identically 0) (E2-5).
- `m_D(p)`, `p = step/30000`: 1 for p < 0.2; `10^(−(p−0.2)/0.3)` for 0.2 ≤ p ≤ 0.5; 0.1 for p > 0.5 (E2-3).
- **H ≡ round-1 `so3hi_exp_linear`**: Adam is element-wise, so two groups with equal hyperparameters and equal
  schedules perform the same update as one `[N,6]` group; regulariser and exposure are unchanged. This is checked, not
  assumed (smoke check K2 and R0, §4.1).
- Methods are evaluated with the v2 scorer (§3.1). `tto` is not computed (not in the source's metrics, :182-189).

### 2.3 Data boundary (:37, :119)
Corrections use only the condition's training images and input cameras. Clean poses are used only for scoring and for
defining perturbations. Val never enters matching, losses or per-view optimisation. Match selection uses images only (no
input or clean poses), so that conditions with identical RGB share one cache (:118). Test is scored once, at the end
(§4.7).

## 3. Experiment blocks

### 3.1 Block E1 — scoring decomposition (MUST-RUN; :39-72)
- **Models**: the 24 round-1 H models (2 scenes × 6 conditions × k0, k1; all present, sha256 checked in s00) — no
  training. Also re-scored with the same scorer: the 24 WP2 `fixed` models of the same cells (E1-6) and the 8 negative-
  control models `exp_linear` and `so3hi` on clean, k0 and k1, both scenes (E1-5). Total 56 re-scores. Of the 20 models
  that the s00 inventory labels `exp1_negctl`, only these 8 clean ones are used (the source names clean, :68); the other
  12 (`exp_linear` on Exposure L5, `so3hi` on Rotation/Translation L5) are not re-scored.
- **Cells** per val view (E1-3): P00 = `aligned` pose (one SE(3), no scale, from the whole training trajectory),
  neutral exposure; P01 = `aligned` pose + interpolated exposure; P10 = `localw` pose + neutral exposure; P11 = `localw`
  pose + interpolated exposure. P00 and P11 are the round-1 `aligned` and `localw` definitions unchanged
  (`protocol.py:172-193, 302-325`, `evaluate.py:137-167`).
- **localw** unchanged (E1-1): Gaussian weights in time, σ = min(2·median training spacing, 0.7 s) (fr1 0.1361 s, fr3
  0.700 s; effective 5.67 / 5.59 images per val view).
- **Interpolated exposure** (E1-2): round-1 rule, linear in time between the two time-adjacent training images' learned
  gains (`np.interp`), injected gain subtracted on Exposure L5 (`evaluate.py:154-159`); the same gain vector is used in
  P01 and P11; never refitted on val.
- **Differences** (per view first, then means; :58-66): P01−P00, P11−P01, P10−P00, P11−P10−P01+P00, and
  (P11−P01)_H − (P11−P01)_fixed per matched val view. For `fixed` (no exposure model) P01 = P00 and P11 = P10 by
  construction; the scorer still computes all four and the identity is a check.
- **Aggregation** (E1-9): per view → run mean → equal weight over seeds, then scenes. Table lists every (scene, seed)
  value; no view-bootstrap interval (views are correlated video frames, :197).
- **Checks with pass conditions**:
  - E1-4 recompute: for every re-scored model, max over val views of |P00_new − aligned_stored| and |P11_new −
    localw_stored| ≤ 0.02 dB (:70); fixed models whose round-1 file has no `localw` (identity alignment) compare P11
    with `aligned`. Failure → stop and check the scorer before any table.
  - E1-5 negative controls on clean (:68), run-mean |Δ| ≤ 0.02 dB for each named pair, k0 and k1, both scenes:
    `fixed`: all six pairs of {P00, P01, P10, P11}; `exp_linear` (no pose learning): P10−P00 and P11−P01;
    `so3hi` (no exposure model): P01−P00 and P11−P10. Depth: for every re-scored model and view, switching exposure at a
    fixed pose leaves the depth map unchanged: per pixel, max |depth(P01) − depth(P00)| and max |depth(P11) −
    depth(P10)| ≤ 1e-6 m over the pixels finite in both maps, identical finiteness masks (a pixel finite in
    one map only fails) and identical support masks. The `fixed` and `so3hi` pairs
    without an exposure model, and the `fixed`/`exp_linear` pose switches on clean, are identities by construction:
    they are scorer-routing checks (the source asks for them), not evidence about the methods. Drift conditions: `fixed`'s P10 ≠ P00 is expected (:68) and reported, not a check.
  - E1-7 camera record: every v2 scoring writes, per val view and cell, the rendered c2w (metric OpenCV and scene
    OpenGL), the localw neighbours and weights, and the two neighbours, weights and gain used for exposure
    (`exp1_cameras.npz` + json summary). Train-camera check on 10 training frames, indices `round(linspace(0, n_train−1,
    10))`: the c2w the model applies in training (`camera_optimizer` + `apply_to_camera`, captured in the training code
    path) equals the exported `P_used` within 1e-5 (rotation entries) and 1e-5 scene units (centre).
  - E1-8 known transforms (unit tests, s02): zero correction → identity (≤ 1e-7); pure rotation of 1°, 5°, 30° about
    x/y/z → angle error ≤ 1e-5 rad, centre unchanged ≤ 1e-7; rotation below the 0.01 rad clamp (0.1°) → `‖RᵀR − I‖_F ≤
    1e-6`, angle relative error ≤ 1e-3; pure translation 0.1 scene units → metric shift 0.1/s m within 1e-6 relative
    (s from `norm.json`: fr1 0.7716238155816608, fr3 0.37338231640317704); OpenGL↔OpenCV and scene↔metric round trip ≤ 1e-9 (float64).
- **Outputs**: four-cell table (per scene × condition, k0 and k1), differences table, controls table; for one val view
  (E1-10: fr1 Rotation L5 k0 H, the val view whose P11−P01 is the median over views; ties → lower index) the four renders
  and the four depth-error maps (:72). Where local and global get closer, report which of the two moved (:72).
- **Failure interpretation**: a control outside tolerance means the scorer is wrong, not a finding; nothing from E1 is
  reported until all controls pass.

### 3.2 Block E2 — rotation/translation groups and DOF diagnostics (MUST-RUN; :74-106)
- **Runs**: H, L, S, D × core five on fr1 k0 (20); DOFrot and DOFtrans × {Rotation L5, Translation L5} on fr1 k0 (4).
- **LR evidence** (E2-4, :80): TensorBoard `learning_rate/<group>` every step (stock, SF §2) plus `lr_log.tsv` every 100
  steps and at steps {0, 1, 999, 1000, 6000, 9000, 15000, 29999} with the lr of `camera_opt_rot`, `camera_opt_trans`,
  `exposure`. Pass (smoke and every run): logged lr equals the closed-form schedule at the listed steps, within 1e-6
  relative where the expected value is > 0 and exactly 0 (|lr| ≤ 1e-15) where it is 0 (pose groups at step 0); for S,
  lr_rot / lr_trans = 10 at every logged step ≥ 1; for D, the logged lr divided by the closed-form H schedule (not a
  logged group) = `m_D(p)` within 1e-6 at every logged step ≥ 1; DOF runs have exactly one pose group.
- **Camera exports** (E2-7, E2-8): every v2 training run writes the refined training c2w (scene GL + metric CV) and the
  raw rotation/translation parameters after N completed iterations, N ∈ {0, 3000, 9000, 18000, 30000} (0/10/30/60/100 %).
  From them: ATE (cm), mean and RMS rotation error (°), and per frame `‖C_used − C_in‖` (cm, the camera's own movement,
  :98) with mean/median/max.
- **Image quality along training** (:98, :106): model snapshots (pipeline state) at N ∈ {0, 3000, 9000, 18000} are
  kept and scored with the v2 scorer (all four cells; 100 % = the run's final scoring) for the 12 curve runs: H, L, S, D
  on Rotation L5 and Translation L5, and the 4 DOF runs. Other runs keep camera exports only.
- **Reading rules** (:100-104, copied): only-translation on Rotation L5 raising global PSNR while the input orientation
  error remains supports "translation partly compensates image misalignment" — read together with the camera movement and
  with `fixed` (map learning); only-rotation close to H with smaller rotation error supports reducing translation; zero
  centre movement of DOFrot is by construction, not evidence; S good on Rotation but clearly worse on Translation means
  it sacrifices true translation recovery; no DOF choice by known perturbation type.
- **Outputs**: LR ablation table (H/L/S/D × core five: P01, P11 PSNR/SSIM/LPIPS, ATE, mean rotation error, RPE, depth
  MAE/coverage, cost); curves of rotation error, centre error and PSNR over training for Rotation L5 and Translation L5
  (H, L, S, D, DOFrot, DOFtrans).
- DOF runs are mechanism diagnostics: they do not enter selection (:193).

### 3.3 Block E3 — single-pair epipolar loss (MUST-RUN; :108-162)
- **Match cache** (built before training, CPU, :116-119):
  - E3-1: SIFT on each training image of the condition at full resolution (fr1 639×479 undistorted PINHOLE from WP2,
    fr3 its own `w×h`), grayscale `cv2.cvtColor(RGB2GRAY)`, OpenCV 5.1.0 `cv2.SIFT_create()` defaults; keypoints already
    in the pixel frame of `K` (no rescale).
  - E3-2: candidate pairs (i, i+g), g ∈ {1, 3, 10}, i = position in the time-ordered `train_filenames`.
  - Matching: brute-force L2, `knnMatch(k=2)` both directions; keep i→j if ratio d1/d2 < 0.75 and mutual nearest neighbour.
  - E3-3: `cv2.findFundamentalMat(FM_RANSAC, ransacReprojThreshold=1.5, confidence=0.999, maxIters=10000)` with
    `cv2.setRNGSeed(20261214 + pair_index)` before each call, `pair_index` = 0-based position in the candidate list
    ordered by gap (1, 3, 10), then by i ascending; used only to filter, never in the loss.
  - Pair kept iff: ≥ 32 F-inliers; inliers cover ≥ 4 of the 4×4 cells (a 4×4 grid of equal cells over `w×h`) in **each**
    image; relative geometry from `E = KᵀFK` + `cv2.recoverPose` on the inliers has ≥ 50 % of the inliers passing
    cheirality ("reliably solvable"); median rotation-compensated parallax angle ∠(R·b_i, b_j) of those inliers ≥ 0.5°
    (b = normalised bearing; excludes near-pure rotation / too-small parallax) (E3-4). Images only: no input or clean pose.
  - E3-5: cache key = sha256 over the ordered list of (training filename, sha256 of its PNG bytes), K, `w×h` and the
    matching parameters above. Conditions with the same key share one cache; expected (checked, not assumed): fr1 clean,
    rotation, translation, scale and yaw share one key; each exposure folder (per k) has its own.
  - Stored: per pair inlier coordinates (full-res px), per frame number of usable partners, inliers and cell coverage;
    build time (first build) and cache sha256.
  - E3-6 checks (s03): 20 kept pairs drawn with `numpy.random.default_rng(20261214)` (7 of gap 1, 7 of gap 3, 6 of gap
    10; fewer if a gap has fewer) drawn as match images and inspected; result per image (ok / suspicious + reason) in
    the check JSON. If > 10 % of training frames have no usable partner: write an investigation (count per cause: blur
    by Laplacian variance, low texture by keypoint count, exposure by mean intensity, small baseline by the parallax
    test), then continue with the frozen thresholds; frames without a partner use the base loss only (:123). A threshold
    change is a plan revision (user). Clean poses are never used to add matches (:119).
- **Loss** (:123-145):
  - each step renders only image i; partner j uniform among i's kept partners (both directions); 32 inliers chosen by
    spatial stratification on i's 4×4 grid, without replacement: each round visits the cells that still hold unchosen
    inliers in a random order and takes one random unchosen inlier from each, until 32 distinct inliers are chosen
    (always possible, kept pairs have ≥ 32; all if exactly 32);
  - E3-7: partner and point draws come only from the term's own `numpy.random.Generator(PCG64(SeedSequence([20261214,
    k])))`; no global torch/numpy/Python RNG is read or advanced (unit test: RNG states identical before/after a call);
  - E3-8: current refined c2w of i and j (scene frame, OpenGL, as `apply_to_camera`) → OpenCV by `R·diag(1,−1,−1)`;
    `R_ji = R_jᵀR_i`, `t_ji = R_jᵀ(C_i − C_j)` in scene units, `F_ji = K⁻ᵀ[t̂_ji]×R_ji K⁻¹` with `t̂ = t/‖t‖` (the distance
    is invariant to the scale of t), K from `transforms.json` at full resolution; computed in float64;
  - `r = (d(x_j, F x_i) + d(x_i, Fᵀ x_j))/2` px, loss `mean Huber_δ=1(r/2)`; total `L = L_base + λ·w(t)·L_E`;
  - E3-9 skips: pair skipped if the metric baseline `‖C_i − C_j‖/s` < 1 mm; point skipped if either line has
    `sqrt(a²+b²)` < 1e-12 (with t̂); counts per step logged (`epi_log.tsv` every 100 steps: steps with term, skipped
    frames without partner, skipped pairs, skipped points, mean r, mean loss);
  - E3-10: the term depends only on the pose parameters of i and j and fixed data: unit tests check non-zero finite
    gradients on both cameras' rotation and translation, zero/None gradient on every Gaussian and exposure parameter from
    `L_E` alone, and a float64 finite-difference check of `∂r/∂params` (relative error ≤ 1e-4).
- **λ** (E3-11, :147): v2 H, fr1 k0 Rotation L5, trained to N = 300 (1 %) and frozen; the next 32 training images of the
  run's own image order that have ≥ 1 usable partner and ≥ 1 non-skipped point ("valid steps") are evaluated on the
  frozen snapshot: `g_base = ‖∇_{θ_i} L_base‖`, `g_E = ‖∇_{θ_i} L_E‖`, θ_i = the 6 pose parameters of camera i, L_base
  = the full training loss without the term. `λ = 0.1 · median(g_base) / median(g_E)`. If a median is < 1e-12 or not
  finite: stop and check projection and gradients (bug), no fallback value. λ is written to DECISIONS.md before any E
  run and used unchanged for all strategies and both scenes. Diagnostic only (not used for λ): the same two medians
  over the pose parameters of both cameras i and j.
- **w(t)** (E3-12): 1 for N < 3000; `1 − (N−3000)/6000` for 3000 ≤ N < 9000; 0 for N ≥ 9000 (term not evaluated).
  Rebound after the term exits (:147): ATE and rotation error at 30 % vs 100 % from the camera exports, for every E run
  and its pair.
- **Pairing** (:151): X and X+E share condition folder, seed k, point cloud, steps, pose and exposure LRs, bundle,
  host and image order; the only difference is the term. Smoke check K3 (§4.1) shows the term-off path is not perturbed.
- **Scale negative control** (E3-13, :160, unit test): all camera centres scaled about frame 0 by 0.98, 1.00, 1.02,
  rotations and matches fixed → every r satisfies |r_scaled − r_1.00| ≤ 1e-9·(1 + |r_1.00|) px (float64; covers r = 0).
- **Outputs**: 4 strategies × term table (paired differences X+E − X; (SE−S) − (HE−H)); epipolar figure (E3-14:
  fr1 Rotation L5 k0, HE run, pair (i, i+3) with i = the kept gap-3 pair closest to n_train/2; 8 of its inliers by the
  grid rule with seed 0; lines under the input cameras, the 30 % export and the final cameras; the depth error of
  training view i at the final camera); cost and skip statistics.

### 3.4 Block SEL — screening selection (MUST-RUN; :191-199)
Frozen §5.3 values (the source's suggested values adopted unchanged, R4). Reference = H (v2, fr1 k0). Candidates = L, S,
D, HE, LE, SE, DE (DOF excluded). Scores: P11 PSNR run mean (= "11 评分"); ATE = SE(3)-aligned centre RMSE (cm) of the
used training cameras; rotation error = **mean** per-frame angle (°) after the same alignment (RMS also reported, R5);
coverage = own-region depth coverage under the global registration (P00 camera).
1. **Protect**: for each core condition, P11(X) − P11(H) ≥ −0.2 dB, and ≥ −0.1 dB on clean; on Translation L5,
   ATE(X) − ATE(H) ≤ +0.2 cm; coverage(X) − coverage(H) ≥ −1.0 pp on each of the core five.
2. **Wrong translation first**: among methods passing 1, require ATE_RotL5(X) ≤ ATE_RotL5(H) − 0.2 cm and
   meanrot_RotL5(X) ≤ meanrot_RotL5(H). Rank the remaining by M = mean(ATE_RotL5, ATE_YawL4) (lower is better). Let b be
   the best; the set T = {X : M(X) − M(b) < 0.2 cm}; choose the X in T with the lowest cost = first-build time of the fr1
   shared match cache (E methods only) + mean training wall time over the core five; if two costs are equal after rounding to whole seconds,
   the lower M wins; if still equal, the earlier in the fixed order L, S, D, HE, LE, SE, DE. No method passes 2 → keep H, report
   why, no confirmation.
3. One seed in screening: no interval; values per run.
Output: `candidate.json` (inputs, every intermediate value, the decision), produced by a script that recomputes from the
run files; the rule is reproducible from the files alone.

### 3.5 Block CONF — cross-scene confirmation (MUST-RUN only with a qualified candidate; :174-178, :197-199)
- **Cells**: fr1 and fr3 × six conditions × k1, k2 × {fixed, H, candidate} = 72 cells; plus the candidate's non-E
  version in the same 24 cells (pairing runs, all 24, :176) only if the candidate has E and its non-E version is not H.
- **No reuse** (B2, B3; :178 "保持同机配对、相同代码与输入"): all 72 cells are trained new on tool with the v2 bundle
  (`fixed` 24, H 24, candidate 24), plus pairing runs (≤ 24) → ≤ 96 new trainings (= the source's 72 + 24). WP2's
  fixed k1 and round-1 H k1 are not used as baselines; their k1 runs (same condition folder and seed) are compared with
  the new v2 `fixed` / H k1 as a reproduction report (same tolerances as R0, fr3 0.35 dB; report only, no consequence).
- **Verdict** (rule 3/4, :197-198): per (scene, seed) paired differences candidate − H and candidate − fixed on all six
  conditions. "Confirmed" iff in each of the 4 (scene, seed) pairs: ATE_RotL5(cand) − ATE_RotL5(H) ≤ −0.2 cm;
  ATE_TransL5(cand) − ATE_TransL5(H) ≤ +0.2 cm; P11_ExpL5(cand) − P11_ExpL5(H) ≥ −0.2 dB. Otherwise "not confirmed",
  with the failing pairs. Cost: per scene, (first-build time of that scene's shared cache + mean candidate training time)
  / (mean H training time) − 1 > 0.20 in either scene → "high-cost control" (rule 3).
- **Claims allowed** (rule 4, :198): ATE lower than H = less side effect of joint optimisation. For inputs with
  translation error (Translation L5, Scale L4, Yaw L4): "improves the input trajectory and the map" only if ATE(cand) <
  ATE(fixed) and depth MAE on the common valid region ≤ fixed's and coverage ≥ fixed's ("没有恶化", no allowance). For Rotation L5:
  report how well the centres were kept and the orientation recovered. Rule 5 (:199) reporting: epipolar error down with
  ATE unchanged → check short baselines, match bias, scale; image better but depth worse → report the trade-off; no
  method passes → full negative result, no re-selection on test.

## 4. Run order, stages and pass conditions

### 4.1 s03 pre-runs (no user gate after it)
| Item | Content | Pass condition |
|---|---|---|
| P1 match cache fr1 | build the shared fr1 cache (clean-RGB set) | identity check: the five core conditions' keys equal (else one cache per key); counts stored; 20-pair inspection done; > 10 % rule applied (§3.3) |
| P2 bundle copies | v2 bundle and a byte copy of the round-1 bundle under `wp4v2/code/` | `sha256sum -c MANIFEST.sha256` OK for both; `PYTHONDONTWRITEBYTECODE=1` in every job |
| K1 smokes (14) | 200-step runs on fr1 k0 Rotation L5: round-1 H (copy), v2 H, v2 H rerun, v2 HE with λ·w ≡ 0, L, S, D, HE, LE, SE, DE, DOFrot, DOFtrans, fixed | exit 0; all losses finite; LR log checks (§3.2) at the smoke's own steps; DOF: one pose group, closed part exactly 0 after 200 steps; E variants: term evaluated on ≥ 1 step, skip counts logged; camera exports at 0/10/30/60/100 % of the smoke length; snapshot written for curve variants |
| K2 code path | v2 H vs round-1 H (smoke); artefacts include the per-group lr trace of every step and the Adam step counters | d(v2, r1) ≤ max(3·d(v2, v2 rerun), 1e-6), d = max |Δ| over pose parameters (as `[t, r]`) and |Δ final total loss|; lr traces equal within 1e-9 relative; Adam step counts equal |
| K3 pairing | v2 HE with λ·w ≡ 0 vs v2 H | same rule as K2 against the H rerun; plus the RNG-state unit test of s02 |
| λ | calibration (§3.3) | λ finite, both medians ≥ 1e-12; written to DECISIONS.md (E3-11 row) before any E run |
| RS | v2 re-score of round-1 `fr1_clean_k0_so3hi_exp_linear` | E1-4 recompute (≤ 0.02 dB per view) |
| R0 | v2 H on `fr1_clean` k0, 30000 steps (counts in the 44) | vs RS: |ΔP11| ≤ 0.20 dB, |ΔATE| ≤ 0.2 cm, |Δcoverage| ≤ 1 pp. Fail → stop, find the cause; a code bug is fixed in s02/s03, anything else goes to the user |

Any failure of P1, P2, K1–K3, λ, RS or R0 blocks s04: the cause is found and written down; a code bug is fixed (new
bundle version and MANIFEST, every smoke and check of this table rerun); if no bug explains it, the user decides
(plan revision). Nothing of s04 starts before all rows pass.

Tolerance 0.20 dB = round-1 stage A's tolerance for the pose-optimising method on fr1 (3·sd of 5 WP2 `so3` seeds =
3·0.066; fr3: 3·0.118 = 0.35 dB) (`../../wp4-correction/refine-logs/orchestration/s03_report.md`). Same-seed reruns are not
bitwise identical on this GPU (`../../wp2-v2-degradations/PROGRESS_LOG.md:48`), hence the rerun-referenced K2/K3.

#### Revision V1 (after data), 2026-12-15 — K2/K3 accepted as noise-limited (user decision)
*Added after the K2/K3 results were known; the rule text above is unchanged and stays the rule as frozen in s01.*
- **What changed.** The s03 gate passes a failed K2 or K3 only if the hand-written file `$OUT/gate_s03_k23_accepted.json`
  exists, records an affirmative user decision (words, date), names the accepted K2/K3 values (d, tolerance, pass), and
  these equal the values the gate recomputes, and if its sha256 list equals every file K2/K3 read (run_meta.json, full
  checkpoints and TensorBoard event files of the four smokes T002–T005). Any changed input → loud FAIL. R0 and every
  other s03 check stay computed and must pass. Code: bundle `wp4v2_bundle_20261214d` (`CODE_CHANGES.md` §7, Codex PASS).
- **Why.** On this GPU the single-rerun rule `d ≤ max(3·d(rerun), 1e-6)` is limited by non-determinism. Attempt c: K2
  PASS (1.474e-3 ≤ 5.064e-3), **K3 FAIL** (2.489e-3 > 2.401e-3). Rerun of T003–T005 (user: "重跑 3 个 smoke 再判"):
  **K2 FAIL** (1.296e-3 > 3.943e-4), K3 PASS (2.465e-3 ≤ 7.000e-3). The 11 H-configuration smokes of attempts b, c and
  the rerun form 3 clusters (within ≤ 4.4e-4, between the two largest 2.2e-3 to 2.9e-3). v2 H, v2 H rerun, HE λ·w=0
  and round-1 H each appear in more than one cluster, so the distance reflects which cluster a run lands in, not its
  code path. lr traces are identical (max rel 0.0) and Adam counters equal in every comparison
  (`orchestration/s03_report.md`, `checks/K23_pairwise_diag_c2.json`).
- **Decided.** By the user ("A吧", relayed by the orchestrator, 2026-12-15) **after** seeing the K2/K3 results. The
  accepted values are the rerun's (K2 1.296e-3 / 3.943e-4 FAIL, K3 2.465e-3 / 7.000e-3 PASS). Recorded in `DECISIONS.md`
  row V1. No tolerance of R0, RS, P1, K1 or λ changed.

### 4.2 s04 minimal 8 → user gate
Order (pairs adjacent): Rotation L5 H, HE, S, SE; Translation L5 H, HE, S, SE (fr1 k0). Pass: 8/8 exit 0, records
complete (§6), synced; interim table from the run files (P01, P11, ATE, mean rotation error, coverage, cost, skip rate,
λ, R0/R0b). R0b: H Rotation L5 and Translation L5 vs round-1 H of the same cells (v2 re-score), same tolerances as R0;
a failure does not stop screening; it is reported (E1's statements are about round-1 H; a cell where v2 H and round-1 H
differ beyond tolerance is named as a limitation when E1 and E2 are read together). **User gate.** No §5.3
rule is applied at the gate (it needs all five conditions).

### 4.3 s05 rest of screening + experiment 1
- 35 trainings: H on scale, yaw (R0b); S on clean, scale, yaw; L × 5; D × 5; HE, SE on clean, scale, yaw; LE × 5; DE × 5;
  DOFrot, DOFtrans × {Rotation L5, Translation L5}. Order: H, then each non-E run followed by its E pair, Rotation/
  Translation L5 first; DOF last.
- 55 re-scores: the remaining 23 round-1 H models, 24 WP2 `fixed`, 8 negative controls (§3.1).
- Pass: 44/44 screening runs ok (a failed run is retried once with an identical config; the retry is logged; a second
  failure is reported, not replaced); all E1 checks pass; `candidate.json` written by the frozen rule and reproducible.

### 4.4 Decision after s05
Qualified candidate (§3.4 rules 1 and 2) → s06. None → no confirmation; the report keeps H and says why.

### 4.5 s06 cross-scene confirmation (only with a candidate)
1. k2 condition folders (C3): validate WP2's `scripts/s03_60_make_condition.py` first by rebuilding one existing folder
   (`fr1_pose_rot_7p34deg_k0`) in a scratch workspace and comparing its printed `input_hash` with WP2's recorded hash;
   then build `fr{1,3}_{pose_rot,pose_trans,exposure}_<L5>_k2` (6) with the round-1 procedure (`F/formal.py:321-334`:
   same arguments, `--k 2`), build each twice and require equal `input_hash`; a difference only in `sparse_pc.ply` is
   accepted as round 1 did (float rounding), anything else stops. Built into `wp4v2/data/…/conditions/`, never into
   `wp2v2`.
2. Match caches (only if the candidate has E): fr3 shared cache; exposure caches fr1/fr3 × k1, k2; same checks as P1.
3. Runs: fixed (24), H (24), candidate (24), pairing (≤ 24), all v2 bundle on tool; order per scene (fr1 first): k1 then
   k2; within each, Rotation L5, Translation L5, Exposure L5, then the rest; within a cell fixed, H, candidate, pairing.
4. Reproduction report: v2 fixed / H k1 vs WP2 fixed / round-1 H k1 (v2 re-scores from s05), report only.
5. Pass: every planned run ok (retry rule as s05), records complete, verdict and cost label written by script.

### 4.6 Must-run vs nice-to-have
Must-run: everything above. Nice-to-have: none added. Cut (source §6, :208-217): cross-frame depth consistency,
multi-pair epipolar, 3D correspondences, joint 2D+3D.

### 4.7 Final test scoring (R9)
After the last val decision (`candidate.json`, the confirmation verdict) is written and its sha256 recorded: every
non-smoke model of this round (screening 44, E1 56, confirmation ≤ 96) is
scored once on test with the four cells, by the same scorer; test images are read only by the scorer (round-1 sealed
handling); no decision, threshold or selection is changed afterwards; numbers go to a separate test table. Pass: every
model of the list scored (exit 0), four cells for every test view of its scene, the list and the pre-test decision
hashes stored with the test table; a failed scoring is retried once and otherwise listed, never replaced.

## 5. Metrics (:182-189)
- Image (R): PSNR, SSIM, LPIPS for P00, P01, P10, P11 (splatfacto/torchmetrics, SF §5); tables lead with P01 and P11.
- Trajectory (R5, R6): ATE RMSE (cm) of centres after global SE(3) (no scale); rotation error mean and RMS (°); RPE at
  training-index gaps 1 and 10, translation RMS (cm) and rotation RMS (°), TUM definition `E_i = (Q_i⁻¹Q_{i+Δ})⁻¹(P_i⁻¹P_{i+Δ})`
  (alignment-free); Sim(3) Umeyama with scale: scale factor and ATE as a scale diagnostic only. For input (`before`) and
  used (`after`) poses, and at the five export points.
- Depth (R7): global-registration (P00) cameras; GT PNG/5000 m; pred expected z-depth / s; support = GT finite > 0 ∧
  pred finite ∧ accumulation ≥ 0.5; MAE, RMSE on own support and coverage; for every paired comparison (X vs H, X vs
  fixed, X+E vs X, candidate vs H/fixed) MAE and RMSE on the common support (per-view intersection), from stored
  per-view support masks and absolute-error maps; empty support → missing, never 0.
- Cost (R8): match build time (first) and cache-reuse time, training wall time, evaluation wall time, peak VRAM
  (allocated/reserved), Gaussian count, E-term time share and skip counts.

## 6. Per-run record (R10, :206)
`config.yml`, command line, `CODE_VERSION.txt` + MANIFEST sha256, env versions (torch, nerfstudio commit, gsplat,
OpenCV), host and driver, input hashes (condition `input_hash`, `pert.npz`, `sparse_pc.ply`, training/val name lists
with sha256), match-cache sha256 (E runs), `lr_log.tsv`, loss log (`loss_log.tsv` every 100 steps: each loss term,
`epi_log.tsv` for E), camera exports (5 points), snapshots (curve runs), per-view results (`val_metrics.json` with the
four cells, depth, masks, `exp1_cameras.npz`), `cost.json`, `run_meta.json`, and failures (`formal_log.tsv` row + error
tail). A run without a complete record does not count as ok.

## 7. Compute budget (tool, one RTX 4060 Ti; generated with the tracker)
Rates: 10.5 min per training and 1.4 min per re-score (round 1 measured, `../../wp4-correction/CLAUDE.md` s04); smoke 3.2 min
(round-1 smoke 190 s); **estimates**: E-term overhead +5 % per E training, λ calibration 5 min, snapshot scoring 1.4 min
each (4 per curve run), match caches CPU-only (not in GPU hours), camera exports negligible.

| Stage | Trainings | Re-scores / short jobs | GPU h |
|---|---:|---|---:|
| s03 pre-runs | 1 (R0, counts in the 44) | 14 smokes, 1 λ, 1 re-score | 1.0 |
| s04 minimal 8 | 8 | 16 snapshot scorings (4 curve runs) | 1.8 |
| s05 rest of screening + E1 | 35 | 32 snapshot scorings (8 curve runs) + 55 re-scores | 8.3 |
| **screening + E1 subtotal** | **44** | | **11.1** |
| s06 confirmation (max) | 72 + ≤ 24 pairing | — | ≤ 17.0 (12.8 without pairing) |
| test (once) | — | ≤ 196 re-scores | ≤ 4.6 |
| **Total (max)** | **≤ 140** | | **≤ 32.7** |

Without a candidate: about 11.1 h + test (100 re-scores, 2.3 h) ≈ 13.4 h. Report deadline 2027-01-04: the maximum is
about 1.4 days of GPU time. Disk: about 0.3 GB per run (round 1) + snapshots → < 60 GB on `/data` (294 GB free).

## 8. Deviations / interpretations (all with source lines)
| # | Source | What the source says | What this plan does | Kind |
|---|---|---|---|---|
| D1 | :35 | H = SO3×R3, lr 0.001 both + one log exposure gain | H ≡ round-1 `so3hi_exp_linear` incl. unstated defaults: 1000-step cosine warm-up, decay to 5e-4·lr₀, stock regulariser, exposure lr 5e-3→5e-4, reg 1.0 | interpretation |
| D2 | :89 | "所有组使用相同的物理位姿正则" | same stock regulariser in every method (scene units, unchanged from round 1), not converted to metres | interpretation |
| D3 | :80 | "除 D 外均沿用相同的相对衰减曲线" | `lr_final = 5e-4·lr₀` per group (round 1 used absolute 5e-7; identical for lr₀ = 1e-3) | interpretation |
| D4 | :87 | D: "将 H 的实际 LR 乘数按对数从 1 降到 0.1" | `lr_D = lr_H(step)·m_D(p)`, m_D log-linear in p | interpretation |
| D5 | :176 | "合规的已有模型可抵扣" | no deduction in screening: H fr1 k0 retrained in the v2 bundle (5 runs, +0.9 h) for same-bundle pairing with HE, LR logs and camera exports; these 5 runs are also the reproduction controls R0/R0b | choice allowed by the source |
| D6 | :50-54 | interpolated exposure from neighbouring training frames | round-1 rule: two time-adjacent training images, injected gain removed on Exposure L5 (evaluator-side) | interpretation |
| D7 | :68 | negative controls "一致"/"基本不变" | run-mean tolerance 0.02 dB borrowed from :70; depth identity ≤ 1e-6 m | interpretation |
| D8 | :184, :197 | equal-weight aggregation; no correlated frames as repeats | no view-bootstrap interval (round 1 had one) | interpretation |
| D9 | :118 | drop near-pure rotation, small parallax, unsolvable pairs | numbers: cheirality ≥ 50 %, median parallax ≥ 0.5°, images only | new numbers (not in source) |
| D10 | :119 | > 10 % without partner → investigate first | investigate, record, continue with frozen thresholds (frames without partner use base loss, :123) | interpretation |
| D11 | :147 | gradient norms "对相机参数" over 32 valid steps on a 1 % snapshot | camera i's 6 parameters; 32 images evaluated on the frozen snapshot | interpretation |
| D12 | :98, :106 | quality at 0/10/30/60/100 % | snapshots + scoring for 12 curve runs only; camera exports for every run | interpretation |
| D13 | :178 | "固定相机、仅学习曝光" control when needed | not trained; round-1 `exp_linear` used as E1 control | interpretation |
| D14 | :178 | "保持同机配对、相同代码与输入" | confirmation trains all 72 cells (fixed, H, candidate) new with the v2 bundle on tool; no WP2/round-1 model is reused there (they give a k1 reproduction report only) | follows source (Codex P1 MAJOR, fixed in s01) |
| D15 | :195 | coverage drop ≤ 1 pp (sentence after Translation L5) | applied on each of the core five | interpretation (stricter) |
| D16 | :196 | "平均旋转误差" | mean angle in the rule; RMS (round 1) reported too | follows source |
| D17 | :197 | confirmation reading | "confirmed" defined per (scene, seed) with the §5.3 thresholds | interpretation |
| D18 | :176 | pairing runs ≤ 24 or 8 with narrower scope | all 24 | choice allowed by the source |
| D19 | :37 | test once after lock | every non-smoke model of the round, four cells, after the last val decision | interpretation |
| D20 | — | (round 1 computed tto) | no tto in v2 | not in source metrics |
| D21 | :174 | confirmation on k2 | k2 condition folders rebuilt with WP2's script (validated on an existing k0 folder) | interpretation |
| D22 | :45 | 24 reused models re-rendered | also 24 fixed + 8 negative-control re-scores (56 in total), no training; the 12 non-clean inventory `exp1_negctl` models are not used (:68 names clean) | interpretation |
| D23 | :178 | extra retrains / missing checkpoints listed separately | no extra retrain is planned; failed-run retries (one, identical config) are logged in `formal_log.tsv` and listed in the report | follows source |
| D24 | :195 | "11 评分" | P11 PSNR run mean (mean over val views of one run) | interpretation |
| D25 | :195 | "深度覆盖率" | own-region coverage under the global-registration (P00) cameras (:186 "全局配准相机下") | interpretation |
| D26 | :196 | "首次预处理加训练成本" in screening | first build time of the fr1 shared match cache (E methods; 0 otherwise) + mean training wall time over the core five; exact ties → lower M, then fixed order L, S, D, HE, LE, SE, DE | interpretation |
| D27 | :197 | cost > +20 % vs H → high-cost control | per scene: (first build of that scene's shared cache + mean candidate training time over its 12 confirmation runs) / mean H training time over the same 12 cells − 1; high-cost if > 0.20 in either scene | interpretation |
| D28 | :198 | "输入本身有平移误差的条件" | Translation L5, Scale L4 and Yaw L4 (Scale moves centres, :26; Yaw re-integrates centres, :27); coverage must not be worse than fixed (no allowance) | interpretation |

## 9. Risks and mitigations
- GPU non-determinism makes H reproduction noisy on perturbed conditions → R0b may fail by noise; it is reported, and
  no reuse depends on it (confirmation trains everything new).
- Pair filters (D9) may leave many fr1 frames without partners at gap 1 (fast camera, small baselines) → > 10 % rule
  records it; the term is still defined; no threshold change without the user.
- λ from one snapshot may be large or small for other strategies → by the source's rule it is not re-tuned; reported.
- Snapshot scoring and E overhead are estimates → s03 measures them; the budget is updated in the s03 report, not the
  plan.
- k2 rebuild may differ from WP2 → validation on an existing k0 folder first; stop on any non-PLY difference.
- Test opened once: any wish to re-select afterwards is refused by rule 5.

## 10. Checklist
- [x] Every source table and output is covered (E1 :72, E2 :106, E3 :162, §5.4 :203-206).
- [x] Every REQUIREMENTS §4 ID frozen in DECISIONS.md.
- [x] Reproduction controls, match checks, smoke checks, negative controls and the selection rule have pass conditions.
- [x] Tracker count = this plan (screening 44 = 1 + 8 + 35; E1 56 re-scores; confirmation 72 + ≤ 24 pairing).
- [x] No extra seeds, ablations or claims; λ is the only calibrated number.
