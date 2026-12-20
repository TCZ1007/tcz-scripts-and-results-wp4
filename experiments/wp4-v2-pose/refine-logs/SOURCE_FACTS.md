# SOURCE_FACTS — WP4 round-1 code as WP4 v2 starts from it (s00, 2026-12-14)

Facts only, each with file:line. No value is chosen here; open choices go to `../REQUIREMENTS.md` §4 (to freeze in s01).

## 0. Which files, which version

| Short | Path | Version / identity |
|---|---|---|
| `B/` | round-1 bundle `Towards_Robuster_3DGS/` — tool `/home/ryan/ws/vamr/wp4/code/wp4_bundle/Towards_Robuster_3DGS/` = local `wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/` | identical: tool `sha256sum -c MANIFEST.sha256` → `MANIFEST OK (95 files)`, local `sha256sum -c` OK; MANIFEST sha256 `6ff6dba6…eae2d`, CODE_VERSION.txt `6053ec85…f0`, tarball `7a7b3af9…e2c6` equal on both sides (`remote-mirror/logs/env/s00_bundle_check.txt`; local check in `PROGRESS_LOG.md` s00) |
| `F/` | the same bundle's `formal/` (round-1 scheduling + analysis) | same MANIFEST |
| `NS/` | tool `/home/ryan/ws/vamr/nerfstudio/nerfstudio/` (editable install of env `nerfstudio_wp2`) | nerfstudio 1.1.5, `6b60855003011b2ca23c2fe3f8e2ca6314c69924`, 0 dirty files (`s00_bundle_check.txt`) |
| `GS/` | tool `~/miniforge3/envs/nerfstudio_wp2/lib/python3.8/site-packages/gsplat/` | gsplat 1.4.0 |
| `W2/` | tool `/home/ryan/ws/vamr/wp2v2/` (WP2 v2: condition generator `scripts/`, `data/<scene>/`) | read only |

Line numbers below are of these files as they are now (bundle lines = local copy = tool copy). Other env facts:
OpenCV `5.1.0` with `cv2.SIFT_create` (`s00_bundle_check.txt`); torchmetrics 1.5.2.

## 1. Pose correction (SO3xR3)

| Fact | Where |
|---|---|
| Round-1 methods: `fixed` = no flags; `so3hi` = `{pose_opt: SO3xR3, pose_lr: 1.0e-3}`; `exp_linear` = `{exposure: linear, exposure_reg: 1.0}`; **`so3hi_exp_linear` (= plan's H) = `{pose_opt: SO3xR3, pose_lr: 1.0e-3, exposure: linear, exposure_reg: 1.0}`** | `B/configs/wp2/methods.yaml:17-18, 64-65, 81-82, 84-85` |
| `pose_lr` only sets the camera optimizer's *initial* lr (`--optimizers.camera-opt.optimizer.lr`); `pose_lr_warmup_steps`, `pose_trans_penalty` not set by any round-1 method (defaults) | `B/robust3dgs/methods/cli.py:129-131`, `cli.py:17-20` |
| Parameters: one `torch.nn.Parameter` `pose_adjustment` of shape `[num_train_cameras, 6]`, zeros at start, layout **`[t (3), r (3)]`** | `NS/nerfstudio/cameras/camera_optimizers.py:109-110`; layout `NS/nerfstudio/cameras/lie_groups.py:31,36,59` |
| Created on **CPU** (`device="cpu"`); its 3x4 correction is moved to the camera's device when applied | `NS/nerfstudio/models/splatfacto.py:286-288`; `camera_optimizers.py:165` |
| Exp map `exp_map_SO3xR3`: translation = `t` copied as is; rotation = Rodrigues of `r` with the angle clamped from below, `sqrt(max(|r|², 1e-4))` (factors evaluated at ≥ 0.01 rad; for smaller `r` the matrix is `I + 0.99998 K + 0.49999 K²`, i.e. very slightly non-orthonormal; tests with known transforms need a tolerance) | `NS/nerfstudio/cameras/lie_groups.py:25-60` (clamp `:38`) |
| Applied to the **training** camera only, inside `Splatfacto.get_outputs` when `self.training` (held-out / eval renders use the given camera unchanged) | `NS/nerfstudio/models/splatfacto.py:543-547` |
| Side of application (stock path, used by all round-1 methods): **`R' = Exp(r) · R_c2w` (left-multiplied: rotation in the world frame about the camera centre), `c' = c + t` (world frame, scene units)** | `NS/nerfstudio/cameras/camera_optimizers.py:155-177`; the robust subclass delegates to it when no shared correction/preconditioning is on: `B/robust3dgs/methods/camera.py:295-299`, `camera.py:254-257` |
| World frame of the corrections = Nerfstudio scene frame: `transform_matrix = T · c2w_gl`, positions × `scale` (`norm.json`: fr1 `0.7716238155816608`, fr3 `0.37338231640317704`), so 1 scene unit = 1/s m; conversion scene ↔ metric OpenCV in `protocol.scene_to_metric` / `metric_to_scene64` (`R_w = R_T^T R_sc`, `C_w = R_T^T (C_sc/s − t_T)`, GL→CV by `diag(1,−1,−1)`) | `W2/data/fr1_desk/norm.json:24`, `W2/data/fr3_long_office_household/norm.json:24`; `B/robust3dgs/wp2/protocol.py:224-246`; dataparser options `protocol.py:66-69` |
| Camera convention: Nerfstudio c2w is **OpenGL** (x right, y up, looking −z); for gsplat it is flipped to OpenCV (`R · diag(1,−1,−1)`) and inverted to a world-to-camera `viewmat` | `NS/nerfstudio/models/splatfacto.py:128-143`; OpenGL stated also in `B/robust3dgs/methods/camera.py:90` and `B/robust3dgs/methods/data.py:89` |
| WP2's injected `pose_rot` is **right-multiplied in the camera frame** (`R' = R Exp(r)`, `r = (l_rad/√3) z`, `C' = C`); `pose_trans` adds `t = (l_m/√3) z` to the centre in the (metric) world frame; `drift_scale`: `C'_j = C_0 + (1+ε)(C_j − C_0)`; `drift_yaw`: `R'_j = R_u(ψ_j) R_j`, centres re-integrated | `W2/scripts/v2_pert.py:37-81` (rot `:50-54`, trans `:55-59`, scale `:60-62`, yaw `:63-75`) |
| Regulariser (stock, on for every SO3xR3 run): `camera_opt_regularizer = 1e-2 · mean‖t‖ + 1e-3 · mean‖r‖` (norms, not squared; `t` in scene units, `r` in rad) | `NS/nerfstudio/cameras/camera_optimizers.py:50-54, 179-185`; added to the loss dict `splatfacto.py:736-739` |
| Robust additions (prior, preconditioning, time offset, spline) exist but are **off** in all round-1 methods used here | `B/robust3dgs/methods/camera.py:38-64, 167-344`; flags `B/robust3dgs/methods/cli.py:13-26` |

## 2. Optimizer parameter groups and schedules

| Fact | Where |
|---|---|
| **Rotation and translation share one parameter and one group**: `param_groups["camera_opt"] = [self.pose_adjustment]` ("exactly the stock group") → one Adam, one lr for all 6 components | `B/robust3dgs/methods/camera.py:307-309`; stock `NS/nerfstudio/cameras/camera_optimizers.py:201-206` |
| `camera_opt`: Adam `lr=1e-4` (overridden to `1e-3` by `pose_lr` in H), `eps=1e-15`; scheduler `ExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0)` | `B/robust3dgs/methods/config.py:47-50` |
| Schedule shape: warm-up 0 → lr over steps 0–999 with a **cosine** ramp (`sin(π/2 · step/1000)`), then log-linear decay from lr to **`lr_final` (absolute 5e-7)** at step 30000; the LambdaLR multiplier is `lr(step)/lr_init`. Because `lr_final` is absolute, changing only the initial lr changes the decay ratio: 1e-3 → 5e-7 is ×5e-4, 1e-4 → 5e-7 is ×5e-3 | `NS/nerfstudio/engine/schedulers.py:92-141` (warm-up `:122-131`, decay `:133-137`, multiplier `:138`) |
| `Optimizers`: one torch optimizer + one scheduler **per group name**; every group needs an entry in the config's `optimizers` dict (else error), except a legacy fallback for `camera_opt` | `NS/nerfstudio/engine/optimizers.py:74-115` (fallback `:89-100`, error `:103-105`) |
| Real lr per group is written every step as `learning_rate/<group>` to the writer (TensorBoard; round-1 runs use `--vis tensorboard`), only for groups that have a scheduler | `NS/nerfstudio/engine/optimizers.py:183-193`; `B/robust3dgs/wp2/train.py:59` |
| Scheduler steps once per iteration, after the optimizer step (skipped only if the AMP grad scaler shrank; mixed precision is off) | `NS/nerfstudio/engine/trainer.py:520-527`; `B/robust3dgs/methods/config.py:29` |
| Other groups (Gaussians): means 1.6e-4 → 1.6e-6, features_dc 2.5e-3, features_rest 1.25e-4, opacities 0.05, scales 5e-3, quats 1e-3 (stock splatfacto values) | `B/robust3dgs/methods/config.py:37-46` |
| 30000 iterations, checkpoint every 2000 steps; after training `make_slim` keeps only `{step, pipeline}` of the final checkpoint in `slim.ckpt` and **deletes the full checkpoints** (no intermediate state survives) | `B/robust3dgs/methods/config.py:26-28`; `B/robust3dgs/wp2/train.py:39, 76-98` |

## 3. Exposure model (`exp_linear`)

| Fact | Where |
|---|---|
| Parameter `exposure_log_gain`, shape `[n_train, 1]`, **init 0**, natural-log gain | `B/robust3dgs/methods/model.py:102-104` |
| Applied in **linear light**: `rgb' = linear_to_srgb(srgb_to_linear(rgb) · exp(a_i))` with IEC 61966-2-1 decode/encode and clipping to [0,1] | `B/robust3dgs/methods/model.py:81-91, 188-200` (linear branch `:195-196`) |
| Applied to the training render only (camera with `cam_idx`, `self.training`); held-out renders are neutral unless the evaluator applies a gain (§5) | `B/robust3dgs/methods/model.py:214-221` |
| Regulariser `exposure_reg = (mean_i a_i)²`, weight `exposure_reg: 1.0` | `B/robust3dgs/methods/model.py:202-205, 245-248`; weight `B/configs/wp2/methods.yaml:84-85` |
| Group `exposure`: Adam `lr=5e-3`, `eps=1e-15`, exponential decay to `5e-4` over 30000 steps, **no warm-up** | `B/robust3dgs/methods/config.py:55-60`; group registration `model.py:140-144` |
| So the plan's "一个对数曝光增益" of H is exactly round-1 `exp_linear`: one natural-log gain per training image, in linear light, mean pulled to 0 | the rows above; plan source `WP4_V2/WP4_Pose_Refinement_Experiments.md:35` |
| Injected exposure in WP2 (for comparison): `L' = 2^g L` in linear light, clipped, sRGB-encoded (log2, not ln) | `W2/scripts/v2_pert.py:193-199` |

## 4. Training loop: where an auxiliary loss and camera exports can go

| Fact | Where |
|---|---|
| One training image per step: `next_train` pops the next index of a shuffled list; `camera.metadata["cam_idx"] = image_idx` (index in the training dataset = time order of `transforms.json`) | `NS/nerfstudio/data/datamanagers/full_images_datamanager.py:343-362` |
| Loss = **sum of all values of the model's loss dict** → a new key added in `RobustSplatfactoModel.get_loss_dict` is optimised with everything else; gradients reach whatever the term depends on (an epipolar term built only from the pose parameters and fixed matches/intrinsics touches no Gaussian or exposure parameter) | `NS/nerfstudio/engine/trainer.py:502-504`; hook `B/robust3dgs/methods/model.py:236-249` |
| The model sees the current step through `step_cb` (BEFORE_TRAIN_ITERATION) → `self.step`; progress = `step / 30000` | `NS/nerfstudio/models/splatfacto.py:433-454`; 30000 `B/robust3dgs/methods/config.py:28` |
| Callbacks: `get_training_callbacks` returns `TrainingCallback`s run at BEFORE/AFTER_TRAIN_ITERATION — the place for an export of the cameras at given progress (0/10/30/60/100 %) or for a scheduled weight `w(t)` | `NS/nerfstudio/models/splatfacto.py:433-450`; `NS/nerfstudio/engine/trainer.py:261-271` |
| The model has no access to the training cameras by default; round 1 hands extra per-image data to the model through the train dataset's metadata (`pose_trajectory`: times + input c2w under `TRAJECTORY_KEY`) — the pattern for passing match caches / partner lists / intrinsics | `B/robust3dgs/methods/data.py:127, 161-171`; read in `B/robust3dgs/methods/model.py:118-131` |
| Current refined c2w of any training camera (no render needed): `camera_optimizer(indices)` → `[n,3,4]` correction, combined as in §1; the evaluator does exactly this for all cameras | `B/robust3dgs/wp2/evaluate.py:88-101` |

## 5. Scoring (round-1 evaluator)

| Fact | Where |
|---|---|
| Inputs per run: training poses used by the model `P_used` (refined if a pose correction is on), input poses `P_in`, clean poses `Q` (from `pert.npz` `c2w_clean`/`c2w_input`, or `split.json` for clean), all metric OpenCV | `B/robust3dgs/wp2/evaluate.py:286-306` |
| **aligned**: `A = align_se3(P_used, Q)`, rigid SE(3), **no scale** (Umeyama on the camera centres, `with_scale=False`; rotations-only fallback when centres are near collinear, sv ratio < 1e-3; `identity` when `P_used == Q` bitwise); held-out pose `A^-1 · G` for every val view | `B/robust3dgs/wp2/protocol.py:24, 172-193, 248-251`; `evaluate.py:307-308, 320` |
| **local**: per val view, each of the two time-adjacent training cameras k gives `P_k Q_k^-1 G`; blended by time (slerp, linear centre); nearest one outside the training span | `B/robust3dgs/wp2/protocol.py:271-299`; `evaluate.py:323` |
| **localw** (round-1 main score): all training cameras' estimates `P_k Q_k^-1 G` averaged with Gaussian weights in time, `σ = min(2 · median training spacing, 0.7 s)`; centre = weighted mean, rotation = chordal mean projected to SO(3). fr1: spacing 0.0681 s, σ 0.1361 s; fr3: spacing 0.3678 s, σ 0.700 s (cap); effective number of training images per val view (1/Σw²) median 5.67 (fr1) / 5.59 (fr3) → "约五个" | `B/robust3dgs/wp2/protocol.py:302-325`; `evaluate.py:324`; numbers `remote-mirror/logs/env/s00_localw_window.txt` (script `scripts/s00_localw_window.py`) |
| Main score in round 1 = `localw` (`analyze.py --score localw` → `report_v{1,2}_localw`); the analyze docstring still says "local" (stale comment, known from round-1 s08) | `F/start.sh:41`; `F/analyze.py:8, 15, 256` |
| **Exposure of held-out views**: `aligned` / `unaligned` render neutral (gain 0); `local`, `localw`, `tto` apply the gain **linearly interpolated in time between the two adjacent training images** (`np.interp` over the time-sorted learned gains) — not the ~5-image localw window | `B/robust3dgs/wp2/evaluate.py:137-167` (interp `:164`), applied `:366-369`; doc `:23-27` |
| For the exposure condition, the **injected** per-image gain (`pert.npz` `exposure__g`, log2) is subtracted from the learned gains before interpolation (evaluator-side information, like the clean poses for alignment); for `linear` mode `inj · ln 2` | `B/robust3dgs/wp2/evaluate.py:154-159, 325-330` |
| Score types written: `["aligned"]` if alignment is identity, else `["unaligned","aligned"]`; `local`,`localw` added if not identity **or** the model has an exposure model; `tto` unless `--no-tto`. So `fixed` on clean/exposure (identity, no exposure) has only `aligned` + `tto`; analyze treats missing `localw` as equal to `aligned` | `B/robust3dgs/wp2/evaluate.py:335-345`; `F/analyze.py:55-56`; reuse rows: `data/reuse_inventory.tsv` col `score_types` |
| Consequence for experiment 1: round-1 files already hold **P00 = `aligned`** (aligned pose, neutral exposure) and **P11 = `localw`** (localw pose, interpolated exposure) for the 24 H models; **P01 (aligned pose + interpolated exposure) and P10 (localw pose + neutral exposure) were never computed** → new score types, re-render of the 24 models | `evaluate.py:356-369` (which camera and gain per type) |
| **tto**: from `aligned`, 6-DoF pose of the held-out camera optimised on its own image, map frozen, 200 steps, Adam lr 1e-3, cosine, best iterate; uses the interpolated gain | `B/robust3dgs/wp2/evaluate.py:200-241, 251-252, 361-365` |
| **ATE / rotation error**: after `A` (same alignment), `ate_trans_cm = RMS ‖A·C_P − C_Q‖ · 100`, `ate_rot_deg = RMS of the angles of R_Q^T R_A R_P`; both for `before` (input) and `after` (used) poses of the training cameras | `B/robust3dgs/wp2/protocol.py:196-208`; `evaluate.py:310` |
| **RPE**: only consecutive training cameras (lag 1), no alignment, RMS translation (cm) and rotation (deg) | `B/robust3dgs/wp2/protocol.py:209-221` |
| Saved per run: `poses.npz` (`Q`, `P_input`, `P_used`, `A`, training names), `val_record.json` (alignment, trajectory, method state incl. all exposure gains, held-out log2 gains), `val_metrics.json` (per view per score type). Not saved: the held-out camera matrices actually rendered, the localw weights/neighbours | `B/robust3dgs/wp2/evaluate.py:331-333, 395-400`; `method_state` `:104-134` |
| **Depth**: rendered depth = gsplat `RGB+ED` channel = **expected z-depth** `Σ w_i z_i / Σ w_i` (pixels with alpha 0 set to the max), divided by the scene scale `s` → metres; GT = PNG / 5000; reference = GT finite and > 0; supported = reference ∧ pred finite ∧ accumulation ≥ 0.5; MAE, RMSE, AbsRel on supported pixels, coverage = supported / reference; empty support → NaN (not 0) | `GS/rendering.py:88-91, 572-577`; `NS/nerfstudio/models/splatfacto.py:588-591, 635-637`; `B/robust3dgs/wp2/evaluate.py:357, 372-374`; `B/robust3dgs/wp2/protocol.py:22, 25, 328-344, 363-364` |
| Depth is computed per score type with that type's camera (so a "global" depth = the `aligned` row); no common-valid-region between two methods is computed | `B/robust3dgs/wp2/evaluate.py:349-378` |
| **PSNR / SSIM / LPIPS**: splatfacto's own: torchmetrics `PeakSignalNoiseRatio(data_range=1.0)`, `SSIM(data_range=1.0, size_average=True, channel=3)`, `LearnedPerceptualImagePatchSimilarity(normalize=True)` (torchmetrics 1.5.2, default `net_type='alex'`), on the full-resolution val image against GT composited with the background | `NS/nerfstudio/models/splatfacto.py:291-296, 758-792`; `evaluate.py:370` |
| Run summary: means over views per score type (PSNR, SSIM, LPIPS, finite-mean MAE, mean coverage, median phase-correlation shift) | `B/robust3dgs/wp2/evaluate.py:379-389` |

## 6. Conditions, levels, splits

| Fact | Where |
|---|---|
| Levels per scene/kind (6 each, index 1–6): fr1 pose_rot `[0.0263, 0.107, 0.439, 1.8, 7.34, 30.0]` deg, pose_trans `[0.0221, 0.0947, 0.406, 1.74, 7.46, 32.0]` cm, drift_scale `[0.0186, 0.0825, 0.366, 1.62, 7.21, 32.0]` %, drift_yaw `[0.00233, 0.00962, 0.0398, 0.165, 0.683, 2.82]` deg/m, exposure `[0.0132, 0.0412, 0.129, 0.406, 1.27, 4.0]` EV; fr3 pose_rot `[…, 1.04, 4.44, 19.0]`, pose_trans `[…, 2.93, 12.6, 53.8]`, drift_scale `[…, 1.15, 5.1, 22.6]`, drift_yaw `[…, 0.0981, 0.406, 1.68]`, exposure `[0.0093, 0.0312, 0.105, 0.354, 1.19, 4.0]` | `W2/data/fr1_desk/levels.json` `"levels"` arrays at lines 696 (pose_rot), 1468 (pose_trans), 2236 (drift_scale), 3021 (drift_yaw), 5011 (exposure); fr3 `W2/data/fr3_long_office_household/levels.json` 698, 1467, 2237, 3025, 5015 |
| So the plan's L5/L4 values are WP2 level 5 (rot, trans, exposure) and level 4 (scale, yaw): fr1 7.34°, 7.46 cm, 1.62 %, 0.165°/m, **exposure L5 = 1.27 EV**; fr3 4.44°, 12.6 cm, 1.15 %, 0.0981°/m, **exposure L5 = 1.19 EV** | same lines; plan `WP4_V2/…:24-28` |
| Exposure "清单": per training image `g_j = level · z_j`, `z_j ~ N(0,1)` from stream `(scene, exposure, k, j)` (PCG64, entropy 20261202), i.e. level = SD of the log2 gain; per-image values stored in the condition's `pert.npz` (`exposure__z`, `exposure__g`, `exposure__g_hat`) | `W2/scripts/v2_cond.py:177-182, 377-380`; `W2/scripts/v2_common.py:27, 210-224` |
| Condition folder names: `<scene>_<kind>_<token><unit>` (`token` = value with `.`→`p`); random kinds (pose_rot, pose_trans, exposure, noise, stride) have one folder per repeat `…_k<k>`, deterministic ones (clean, drift_*) one folder for all k | `F/formal.py:52-55, 112-114, 136-143`; `B/robust3dgs/wp2/protocol.py:72-78` |
| Experiment-1 cells: fr1 `fr1_clean`, `fr1_pose_rot_7p34deg`, `fr1_pose_trans_7p46cm`, `fr1_drift_scale_1p62pct`, `fr1_drift_yaw_0p165degpm`, `fr1_exposure_1p27ev`; fr3 `fr3_clean`, `fr3_pose_rot_4p44deg`, `fr3_pose_trans_12p6cm`, `fr3_drift_scale_1p15pct`, `fr3_drift_yaw_0p0981degpm`, `fr3_exposure_1p19ev` — all inside round 1's window (pose_rot/trans levels 3–5, drift 3–4, exposure 4–5) | `F/formal.py:57-61`; `data/reuse_inventory.tsv` |
| Train/val/test lists: `W2/data/<scene>/split.json` `frames[].split` (+ `split.lock.json`): fr1 215 / 36 / 36, fr3 186 / 31 / 32; the condition's `transforms.json` carries `train_filenames` (kept training frames, time order) and the held-out frames; no frame is dropped for the kinds above (only `stride` drops) | `W2/scripts/v2_cond.py:9-11, 234-239, 246-275`; counts `remote-mirror/logs/env/s00_localw_window.txt` (n_train, n_val) |
| Round-1 condition folders are links from `wp4/outputs/vamr/wp2v2/data/<scene>/conditions/` to WP2 (tool, else va archive) | `F/formal.py:286-319` |
| **k2 condition folders for the random kinds at the exp-1 levels do not exist** (neither on tool nor in the va archive): `fr1_pose_rot_7p34deg_k2`, `fr1_pose_trans_7p46cm_k2`, `fr1_exposure_1p27ev_k2`, `fr3_pose_rot_4p44deg_k2`, `fr3_pose_trans_12p6cm_k2`, `fr3_exposure_1p19ev_k2`; round 1 rebuilds missing folders with WP2's own `s03_60_make_condition.py` and compares the input hash | `data/reuse_inventory_summary.json` `k2_conditions_missing`; `F/formal.py:300-345` (rebuild `:321-334`) |

## 7. Seeds and the initial point cloud

| Fact | Where |
|---|---|
| Repeat `k` = both seeds: `--machine.seed k` and `--pipeline.datamanager.train-cameras-sampling-seed k` | `B/robust3dgs/wp2/train.py:60-61` |
| `machine.seed` seeds Python `random`, `numpy` and `torch` globally once at start | `NS/nerfstudio/scripts/train.py:82-86, 97` |
| Image order: own `random.Random(train_cameras_sampling_seed)` instance, a new shuffled permutation of all training indices per epoch (strategy `random`, default) | `NS/nerfstudio/data/datamanagers/full_images_datamanager.py:72, 76, 143-152, 343-350` |
| Consequence: anything new that draws from the **global** torch/numpy/Python RNGs during training shifts the random numbers seen by the rest of training (the image order is safe, it has its own generator); a matching/sampling step needs its own generator (plan: "单独为特征匹配分配随机数流") | same lines |
| Initial point cloud = the condition's `sparse_pc.ply`, loaded by the dataparser (`load_3D_points=True`) as splatfacto's seed points | `B/robust3dgs/methods/config.py:32`; `NS/nerfstudio/data/dataparsers/nerfstudio_dataparser.py:352-354`; `NS/nerfstudio/models/splatfacto.py:241-243` |
| It is built by WP2 from the **kept training frames with the condition's own input poses, own (perturbed) colours and clean sensor depth**: every 4th pixel, 0.1–5 m, voxel 0.02 m mean, cap 300k with `default_rng(0)`; built twice, bytes must match; × T | `W2/scripts/v2_cond.py:12-13, 78-97, 350-367`; constants `W2/scripts/tum_lib.py:25, 38-41` |
| So all methods and seeds of one condition folder share one point cloud (deterministic; per-k folders for random kinds differ only through their inputs); `depth_init` (WP4's own back-projection) is off in every round-1 method | above; `B/robust3dgs/methods/cli.py:38-39`; `B/configs/wp2/methods.yaml` (no `depth_init`) |

## 8. Reuse inventory (summary; table in `data/reuse_inventory.tsv`)

Made on tool by `scripts/s00_reuse_inventory.py` (read only; checkpoint sha256 compared with WP4 `run_meta.json` /
WP2 manifest lock). Rows: 92. `present` = checkpoint there with matching sha256, one `config.yml`, an evaluation there.

| Use | present | missing |
|---|---:|---:|
| exp1: `so3hi_exp_linear` (H), 2 scenes × 6 cells × k0,k1 | **24** | 0 |
| exp1_fixed: `fixed` (WP2's runs, WP4 re-score), 2 × 6 × k0,k1 | 24 | 0 |
| exp1_negctl: `exp_linear` (clean, exposure L5) and `so3hi` (clean, rot L5, trans L5), k0,k1 | 20 | 0 |
| conf_H_k1 / conf_fixed_k1 (subsets of the above, k1) | 12 / 12 | 0 / 0 |
| conf_k2: `fixed` and `so3hi_exp_linear` k2, 2 × 6 | 2 (`fr1_clean_k2_fixed`, `fr3_clean_k2_fixed`) | 22 |

Source: `remote-mirror/data/reuse_inventory_summary.json` (copy in `data/`), log `remote-mirror/logs/env/s00_reuse_inventory.log`.
The 24 `fixed` checkpoints are WP2's: 22 in the va archive (`/data/vamr-va/vamr/wp2v2/outputs/…`), 2 on tool (`wp2v2`), as
WP2's manifest lock says; their WP4 round-1 re-scores are in `wp4/outputs/wp2_rescore/<scene>/<run>/eval/`.
