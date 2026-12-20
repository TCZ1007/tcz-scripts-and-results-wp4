# SOURCE_FACTS — the WP4 v2 code (bundle d) and its inputs as WP4 v3 starts from them (s00, 2026-12-16)

Facts only, each with file:line (code) or file + column/key (data produced in s00: `data/exp1_inventory.tsv` has a
header line + 72 rows in the order condition → scene → k → method, i.e. lines 2–73). Nothing here is chosen; every open value is listed in `../REQUIREMENTS.md` §4 (frozen
in s01). Plan source: `../../WP4_V3/WP4_v3_Plan.md` (cited as "plan §x").

## 0. Which files, which version

| Short | Path | Identity (evidence) |
|---|---|---|
| `B/` | tool `/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS/` = local `../wp4-v2-pose/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS/` | MANIFEST.sha256 `7a0e2c5a…3729` on both sides; `sha256sum -c` OK on tool (124 files, `remote-mirror/logs/env/s00_env_facts.txt`) and locally (PROGRESS_LOG s00). Line numbers below = this file content |
| `F2/` | the same bundle's `formal_v2/` (v2 queue, `env.sh`, `make_k2.py`) | same MANIFEST |
| `NS/` | tool `/home/ryan/ws/vamr/nerfstudio/nerfstudio/` (editable install in env `nerfstudio_wp2`) | nerfstudio 1.1.5, HEAD `6b60855003011b2ca23c2fe3f8e2ca6314c69924`, 0 dirty files (`s00_env_facts.txt`) |
| `W2/` | tool `/home/ryan/ws/vamr/wp2v2/scripts/` (WP2 v2 generator) = local `../wp2-v2-degradations/remote-mirror/tool/scripts/` | sha256 of the 11 files used here equal on both sides (`v2_common.py f2956571…`, `v2_pert.py 3de15c2f…`, `v2_cond.py 4f03c721…`, `tum_lib.py 34ceb630…`, `s03_20_norm.py 64ba55d6…`, …; `s00_env_facts.txt`, PROGRESS_LOG s00) |
| `D/` | tool `wp4v2/outputs/vamr/wp2v2/data/<scene_dir>/` (WP4 v2's condition workspace = `--wp2-root` of every v2 run and score; links to WP2 data + the k2 folders) | `run_meta.json` `cwd` = `/data/vamr/wp4v2/outputs/vamr/wp2v2` in all 72 models (`data/exp1_inventory.tsv` col `wp2_root_meta`) |

Env: gsplat 1.4.0, torch 2.1.2+cu118, OpenCV 5.1.0, numpy 1.24.4, **scipy 1.10.1 present** (`s00_env_facts.txt`).

## 1. The v2 scorer (`B/robust3dgs/v2/score.py`)

| Fact | Where |
|---|---|
| Four cells: P00 = `aligned` pose + neutral exposure, P01 = `aligned` + interpolated exposure, P10 = `localw` + neutral, P11 = `localw` + interpolated | `B/robust3dgs/v2/score.py:37-39`; docstring `:4-11` |
| **`alignment.A`** = `align_se3(P_used, Q)`: rigid SE(3) **mapping the optimised training cameras onto the clean training cameras** (`A · P_j ≈ Q_j`), side = map → GT. `P_used` = training cameras the model uses (refined via `camera_optimizer`, metric OpenCV, kept-names = time order); `Q` = `pert.npz` `c2w_clean[kept]` (clean training poses, metric OpenCV); stored as `rec["alignment"] = {A, info, refined}` | `score.py:193-199, 206-216`; `B/robust3dgs/wp2/protocol.py:172-193` |
| `align_se3`: if `P == Q` bitwise → `A = I` (`branch identity`); else Umeyama on the **camera centres only, no scale** (`with_scale=False`), unweighted; fallback `rotations` (chordal mean of `R_Q R_P^T`) when the centre spread is near collinear (`sv[1] < 1e-3 sv[0]`) | `protocol.py:172-193`; ratio `protocol.py:24`; Umeyama `protocol.py:147-163` |
| In the 72 exp-1 models: `branch` = `umeyama_centres` 64, `identity` 8 (= fixed on Clean and Exposure L5, both scenes, k1/k2) | `data/exp1_inventory.tsv` col `align_branch`; identity branch `protocol.py:178-179` |
| **P00 / P01 query pose** = `A^-1 · G` per held-out view (`G` = clean val pose `split.json` `c2w_cv`, metric OpenCV), converted to the scene frame by `metric_to_scene64` and written into the dataparser camera before rendering; if A is the identity the dataparser camera itself is rendered (that is "U") | `score.py:261-264, 313-318`; `protocol.py:248-251` (`aligned_heldout`) |
| **P10 / P11 (localw)**: every training camera k gives `P_k Q_k^-1 G`; Gaussian weights in time, σ = min(2 · median spacing, 0.7 s), weighted mean centre + chordal-mean rotation | `score.py:266-268`; `protocol.py:302-325` |
| **Where the query pose comes from / where a transform can go**: the held-out camera is the dataparser's eval camera (`dpo.cameras`, built from `transforms.json` `transform_matrix` = `T·G_gl`, centre × s); the scorer overwrites `cam.camera_to_worlds[0]` with a scene-frame GL [3,4] matrix just before `model.get_outputs_for_camera(cam)` → a left-multiplied map transform can be applied as `metric_to_scene64(A^-1 · G)` exactly as P00 does (no model change) | `score.py:261, 313-321`; `NS/nerfstudio/models/splatfacto.py:746-756` (`get_outputs_for_camera` → `get_outputs`), `:529-547` (eval: `optimized_camera_to_world = camera.camera_to_worlds`, no camera optimizer outside training) |
| **Neutral exposure (gain 1)** = the cell renders with the model's output `rgb` unchanged (`GAIN_OF False` → `apply_gain` not called). The exposure model acts only on training renders with `cam_idx` while `self.training` | `score.py:39, 323-324`; `B/robust3dgs/methods/model.py:251-257` (training only), `:225-233` (`apply_exposure`) |
| Interpolated exposure (P01/P11): learned per-image ln gains interpolated linearly in time between the two time-adjacent training images (`np.interp`), injected `exposure__g` (log2) · ln 2 removed first on Exposure L5 | `B/robust3dgs/wp2/evaluate.py:137-167`; `score.py:269-274` |
| **Depth**: rendered depth = splatfacto `RGB+ED` expected depth (pixels with alpha 0 set to the image max), divided by the scene scale `s` → m; GT = TUM PNG / 5000; reference = GT finite and > 0; support = reference ∧ pred finite ∧ accumulation finite ∧ **accumulation ≥ 0.5**; MAE/RMSE/AbsRel on support, coverage = n_sup / n_ref; empty support → NaN | `score.py:326-334`; `NS/nerfstudio/models/splatfacto.py:588-591, 635-637`; `protocol.py:22, 25, 328-344, 363-364` |
| Per-view support mask and abs. error under the P00 camera saved (`val_depth_P00.npz`); a common-support MAE for two runs exists in `common_support_depth` (empty intersection → NaN) | `score.py:330-332, 400`; `B/robust3dgs/v2/geometry.py:146-163` |
| **`trajectory` field**: `before` = `trajectory_metrics(P_in, Q)`, `after` = `trajectory_metrics(P_used, Q, P_in)`, plus `round1_after`, `measured_perturbation`, `n_train` | `score.py:217-219` |
| `trajectory_metrics`: **ATE after the same unscaled `align_se3`** (RMSE of centres, cm), rotation error mean/RMS after that alignment, **RPE lag 1 and lag 10 without alignment** (`E = (Q_i^-1 Q_{i+lag})^-1 (P_i^-1 P_{i+lag})`, translation RMS cm, rotation RMS deg), Sim(3) scale + ATE (diagnostic), `move_cm` = per-frame `|C_P − C_in|` (mean/median/max) | `B/robust3dgs/v2/geometry.py:97-134`; `measured_perturbation` (unaligned per-frame error of the input) `:137-143` |
| No unaligned centre RMSE / unaligned rotation error is computed anywhere in the scorer (plan §1.4 needs them) | `geometry.py:112-134` (only aligned ATE + RPE) |
| PSNR/SSIM/LPIPS = splatfacto's `get_image_metrics_and_images` on the full image (torchmetrics) | `score.py:325`; `NS/nerfstudio/models/splatfacto.py:758-760` |
| Checks the scorer gates on: train-camera check (10 frames, 1e-5), dataparser cameras = condition input poses (1e-6), exposure-interp consistency, depth identity P01=P00/P11=P10, no-exposure identity; dataparser scale must equal `norm.json` scale | `score.py:188-189, 210-243, 260, 301, 344-349, 380-384` |
| Outputs: `eval_v2/val_{metrics,record,summary}.json`, `val_exp1_cameras.{npz,json}` (per view/cell c2w scene GL + metric CV, localw weights, `P_used`, `P_input`, `Q`, `A`, train names), `val_depth_P00.npz`; test → `sealed_v2/` only with `--allow-test` | `score.py:171, 385-415`; test refused without `--allow-test` `:161-162` |
| The scorer reads `Q` and `G` (GT) by design; it never writes into a reused run folder unless that folder is a v2 run (`--out-dir` otherwise) | `score.py:171-173, 193-199, 262` |
| Loading: the run's own `config.yml`, `slim.ckpt`, `test_mode=split`; epipolar off | `score.py:45-69` |

## 2. Coordinates, poses, normalisation

| Fact | Where |
|---|---|
| Metric frame of all stored poses: **OpenCV c2w (x right, y down, z forward), TUM world, metres**; `split.json` `c2w_cv` = associated groundtruth row (no interpolation) | `W2/s03_10_prepare_scene.py:10, 227`; `W2/v2_pert.py:3` |
| Scene frame (Nerfstudio): `c2w_scene_gl = T · c2w_cv · diag(1,−1,−1,1)`, centre × s; inverse `scene_to_metric`: `R_w = R_T^T R_sc · diag(1,−1,−1)`, `C_w = R_T^T (C_sc/s − t_T)`. **1 scene unit = 1/s m** | `B/robust3dgs/wp2/protocol.py:224-246`; `W2/v2_cond.py:56-66, 253` |
| **Input poses X_i** of a v2 model: (a) `D/conditions/<cond>/pert.npz` `c2w_input` (all training positions, metric CV; `kept_positions` selects), (b) the dataparser training cameras (`transforms.json`), (c) `v2rec/cameras/step-030000.npz` `c2w_input_metric_cv` / `c2w_input_scene_gl`, (d) `eval_v2/val_exp1_cameras.npz` `P_input`. In all 72 models (b) = (a) within 1e-6 (scorer check), (d) = (a) bitwise, (c) = (d) ≤ 5.7e-7 | `W2/v2_cond.py:371-373`; `score.py:207-212`; `B/robust3dgs/v2/record.py:105-115`; `B/robust3dgs/v2/train.py:122-132`; numbers `data/exp1_inventory.tsv` cols `max_abs_*` |
| **Final poses P_i**: `v2rec/cameras/step-030000.npz` `c2w_metric_cv` (metric CV) and `c2w_scene_gl` (scene GL, = `refined_scene_poses`), raw parameters `pose_trans`, `pose_rot` (scene units / rad); also `eval_v2/val_exp1_cameras.npz` `P_used`. Order = `names` (time order of `transforms.json`), equal to the eval order in all 72 | `record.py:105-115`; `train.py:122-132, 282`; `data/exp1_inventory.tsv` col `export_order_eq_eval_order` |
| `refined_scene_poses`: `R' = Exp(r) · R`, `c' = c + t` in the scene frame (world-side, left-multiplied rotation about the camera centre) | `B/robust3dgs/wp2/evaluate.py:88-101`; stock `NS/nerfstudio/cameras/camera_optimizers.py:155-177` |
| **`norm.json`** (per scene, one file, shared by every condition/method/seed): `T` = `nerfstudio.cameras.camera_utils.auto_orient_and_center_poses(poses_gl_float32, method='up', center_method='poses')` on the **clean training cameras only** (time order), `s = 1/max|t'|` (nerfstudio_dataparser.py:244-246 copied) | `W2/s03_20_norm.py:2, 8-9, 26-33, 47-56`; `W2/v2_cond.py:42-53`; `NS/nerfstudio/cameras/camera_utils.py:520-623` ("up" `:582-619`, transform `:617-619`) |
| s values: fr1 `0.7716238155816608`, fr3 `0.37338231640317704` (`norm.json` `scale_repr`; every one of the 72 `run_meta.json` `norm_scale`) | `s00_env_facts.txt`; `data/exp1_inventory.tsv` col `norm_scale`; generator writes it `W2/s03_20_norm.py:51-52` |
| The normalisation is applied by the **generator** (it writes `transform_matrix = T·c2w_gl` for **all** scene frames, train + val + test, in one float32 batch, and the PLY × T), not by the dataparser | `W2/v2_cond.py:9-13, 56-74, 246-273` (`:253`) |
| **Dataparser auto orient/centre/scale off**: every run passes `--orientation-method none --center-method none --auto-scale-poses False --scale-factor s` | `B/robust3dgs/wp2/protocol.py:66-69`; used `B/robust3dgs/wp2/train.py:65`; generator's copy `W2/v2_cond.py:429-432`; effect in `NS/nerfstudio/data/dataparsers/nerfstudio_dataparser.py:225-249` ("none" branch `NS/nerfstudio/cameras/camera_utils.py:620-624` still subtracts a zero translation) |
| Loader checks `norm.json` T against its own float32 hex; the scorer requires dataparser scale == `norm.json` scale | `protocol.py:57-63`; `score.py:188-189`; generator side `W2/v2_common.py:500-515` |
| Held-out cameras in `transforms.json` depend on T: with a per-cell T (plan §1.2) the val/test `transform_matrix` entries change per cell (WP2 checks them equal to the clean condition, `W2/s03_70_check_condition.py:8-9`) | `W2/v2_cond.py:253-266` |

## 3. Methods in bundle d

| Fact | Where |
|---|---|
| v2 methods file (default of `robust3dgs.v2.train`): `fixed {}`, **`H` = `{pose_opt: SO3xR3, pose_split: true, pose_rot_lr: 1e-3, pose_trans_lr: 1e-3, exposure: linear, exposure_reg: 1.0}`**, **`HE` = H + `{epipolar: true, epi_lambda: file}`**, L, S, D, LE, SE, DE, DOFrot, DOFtrans; **no `exp_linear` entry** | `B/configs/wp4v2/methods.yaml:6-17`; default path `B/robust3dgs/v2/train.py:34` |
| Round-1 methods file (still in bundle d, unchanged): `exp_linear = {exposure: linear, exposure_reg: 1.0}` (targets clean, exposure), `so3hi_exp_linear = {pose_opt: SO3xR3, pose_lr: 1e-3, exposure: linear, exposure_reg: 1.0}` (one [N,6] group) | `B/configs/wp2/methods.yaml:64-66, 84-86` |
| Flags actually used by the 72 exp-1 models (from their `run_meta.json`): fixed `{}`; H and HE as above; HE `λ = 1.41052e-4` (`0.00014105213898773524`) | `data/exp1_inventory.tsv` cols `flags`, `epi_lambda`; written by `B/robust3dgs/v2/train.py:265-269` |
| `pose_split`: rotation and translation as two `[N,3]` parameters in groups `camera_opt_rot` / `camera_opt_trans`; `pose_adjustment = cat[pose_trans, pose_rot]` so the stock forward, `apply_to_camera`, regulariser and metrics are unchanged; with equal hyper-parameters the update equals round 1's single group (Adam element-wise) | `B/robust3dgs/methods/camera.py:65-74, 357-396`; flags `B/robust3dgs/methods/cli.py:51-58, 112-131`; CLI `cli.py:134-149` |
| Pose lr: lr0 1e-3, warm-up 1000 steps (cosine from 0), log-linear decay to `5e-4 · lr0` at 30000 | `B/robust3dgs/v2/schedule.py:11-13, 25-54`; config groups `B/robust3dgs/methods/config.py:80-87` |
| **Regulariser `1e-2 · mean‖t‖ + 1e-3 · mean‖r‖`** (norms, `t` in scene units, `r` rad), on for every SO3xR3 run | `NS/nerfstudio/cameras/camera_optimizers.py:50, 53, 179-185`; split keeps it `camera.py:360-363` |
| Exposure model `linear`: one natural-log gain per training image (`exposure_log_gain [N,1]`, init 0), `rgb' = linear_to_srgb(srgb_to_linear(rgb)·exp(a_i))`, training renders only; regulariser `(mean a)²` weight 1.0; lr 5e-3 → 5e-4, no warm-up | `B/robust3dgs/methods/model.py:103-113, 126, 225-243, 251-257, 284-285`; `schedule.py:14, 57-58`; `config.py:57-60` |
| **"Frozen cameras"** = `pose_opt` off (default `off`): `RobustCameraOptimizerConfig(mode="off")`, no `camera_opt*` group, `apply_to_camera` returns the input camera; `refined_scene_poses` returns `refined=False` | `B/robust3dgs/methods/cli.py:15`; model config default `B/robust3dgs/methods/model.py:32`; `NS/nerfstudio/cameras/camera_optimizers.py:157-158`; `evaluate.py:93-96` |
| **Fixing one camera (first frame)**: the stock `CameraOptimizer` has `non_trainable_camera_indices` (output replaced by identity) but splatfacto creates its optimizer **without** it (`setup(num_cameras=..., device="cpu")`) → locking frame 0 needs a code change | `NS/nerfstudio/cameras/camera_optimizers.py:97, 104, 137-140`; `NS/nerfstudio/models/splatfacto.py:286-288`; robust forward `camera.py:283-303` |
| **Camera exports during training**: `v2rec/cameras/step-NNNNNN.npz` at `round(f · max_iters)` for **f ∈ {0, 0.1, 0.3, 0.6, 1.0}** (0/3000/9000/18000/30000 in all 72 models) — the plan's 0/1/5/10/30/100 % (§3.1) is a different list (`EXPORT_FRACTIONS` is one constant) | `B/robust3dgs/v2/schedule.py:18, 70-76`; `record.py:53, 73-74, 88-89, 105-115`; `data/exp1_inventory.tsv` col `exports` |
| Record completeness (`record_problems`) requires every export point to exist with metric cameras | `B/robust3dgs/v2/train.py:135-151` |
| Seeds: repeat k → `--machine.seed k` and `--pipeline.datamanager.train-cameras-sampling-seed k`; epipolar seed k | `B/robust3dgs/wp2/train.py:60-61`; `B/robust3dgs/v2/train.py:117-118, 266` |
| Run naming `<cond_base>_k<k>_<method>`; run dir `<out>/<scene>/runs/<run_id>`; condition folder `<base>_k<k>` if it exists, else `<base>` (deterministic kinds) | `B/robust3dgs/wp2/protocol.py:72-84`; `B/robust3dgs/wp2/train.py:50-51` |
| **Mapping process reads val images**: `robust-splatfacto` evaluates one val image every 100 steps and all val images every 1000 steps (metrics only, no selection); the eval dataset = `transforms.json` `val_filenames` | `B/robust3dgs/methods/config.py:25-28`; `NS/nerfstudio/engine/trainer.py:534-566`; `NS/nerfstudio/data/datamanagers/full_images_datamanager.py:123, 186-205`; `NS/nerfstudio/data/dataparsers/nerfstudio_dataparser.py:197` |
| `slim.ckpt` = `{step, pipeline}` of the final step (29999); full checkpoints deleted unless `--keep-full` | `B/robust3dgs/wp2/train.py:76-98`; `B/robust3dgs/v2/train.py:281`; step `data/exp1_inventory.tsv` col `step` |

## 4. Condition generator (WP2 v2, `W2/`)

| Fact | Where |
|---|---|
| Entry: `s03_60_make_condition.py <scene> --comp KIND=LEVEL [--comp …] --k K [--group G]` → `v2_cond.build_condition`; refuses to overwrite; prints the fixed-arm `input_hash` | `W2/s03_60_make_condition.py:1-42`; `W2/v2_cond.py:281-331` |
| **It writes into WP2's own workspace**: `WS = dirname(scripts/)`, `DATA = WS/data` → must run in a separate workspace whose `scripts/` and scene data are links (round 1 / v2 `make_ws`) | `W2/v2_common.py:20-23`; `F2/make_k2.py:42-55` |
| Pose kinds (metric CV, training positions in time order): `pose_rot` `R' = R Exp((l_rad/√3) z)` (right-multiplied, camera frame), `C' = C`; `pose_trans` `C' = C + (l_m/√3) z` (world), `R' = R`; `drift_scale` `C'_j = C_0 + (1+ε)(C_j − C_0)`; `drift_yaw` `R'_j = R_u(ψ_j) R_j`, centres re-integrated from `C'_0 = C_0` | `W2/v2_pert.py:37-81` |
| Random streams: `Generator(PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j]))))`; `pose_rot`/`pose_trans` draw `z = standard_normal((n_train, 3))` from **separate streams** (kind ids 1, 2); exposure per image `(scene, 6, k, j)` | `W2/v2_common.py:27-29, 210-224` |
| **Joint conditions**: at most two kinds, only the pairs `(pose_rot, blur)`, `(pose_trans, blur)`, `(exposure, noise)`, and **only for fr1** → `pose_rot + pose_trans` (Mixed) and any fr3 joint are refused today | `W2/v2_common.py:41`; `W2/v2_cond.py:114-130` (`:128-129`), `:294-295` |
| Stacking order `stride, blur, exposure, noise, pose_rot, pose_trans, drift_scale, drift_yaw`; `pose_chain` applies the geometric kinds in that order (rot then trans: rotation and centre changes are independent) | `W2/v2_common.py:40`; `W2/v2_cond.py:218-231` |
| Folder name: `<scene>_<kind>_<token><unit>[__<kind>_<token><unit>]_k<k>`; `_k<k>` only if a random kind (or stride) is present; token = positional decimal with `.`→`p` (e.g. Mixed fr1 k3 would be `fr1_pose_rot_2deg__pose_trans_3cm_k3`) | `W2/v2_common.py:259-277` |
| Production conditions need `levels.lock.json`; level > 0; k ≥ 0 | `W2/v2_cond.py:296-309` |
| Exp-1 levels used: fr1 rot 7.34°, trans 7.46 cm, scale 1.62 %, yaw 0.165°/m, exposure 1.27 EV; fr3 4.44°, 12.6 cm, 1.15 %, 0.0981°/m, 1.19 EV (folder names of the 72 models) | `data/exp1_inventory.tsv` col `cond_base`; level arrays `D/fr1_desk/levels.json:696` (pose_rot), `:1468` (pose_trans), `:2236` (drift_scale), `:3021` (drift_yaw), `:5011` (exposure); `D/fr3_long_office_household/levels.json:698, 1467, 2237, 3025, 5015` |
| Outputs per condition: `transforms.json`, `sparse_pc.ply`, `pert.npz` (`kinds`, `levels`, `k`, `train_rgb`, `kept_positions`, `c2w_clean`, `c2w_input`, `<kind>__z`, `<kind>__r_rad`/`t_m`, exposure arrays), `pert_stats.json` (request, measured `l_hat`), `CONDITION_MANIFEST.json` (files sha256, generator sha256, stream rule, normalisation), all read-only | `W2/v2_cond.py:362-426` |
| **Generator checks** (`s03_70_check_condition.py`): FILES, ID, P01 (held-out frames = clean condition), P02 (only the declared quantity changes; kind invariants), **P03 regenerated from (scene, kinds, levels, k): z/poses bitwise = `pert.npz`, images pixel-identical, PLY byte-identical**, **P05 measured `l_hat` from the files = `pert_stats.json` = the definition**, N1 dataparser, PLY | `W2/s03_70_check_condition.py:1-21, 212, 226, 243-288` |
| Measured value: `pose_rot` `l_hat` = RMS angle of `R_j^T R'_j` (deg), `pose_trans` = RMS `|C' − C|` (cm) | `W2/v2_pert.py:109-120`; stats `W2/v2_cond.py:436-460` |
| Seeds in names and training: folder `…_k<k>` (random kinds) carries the data seed; the run name `…_k<k>_<method>` and `--machine.seed k`, `--train-cameras-sampling-seed k` carry the training seeds (one k for all) | `W2/v2_common.py:275-276`; `B/robust3dgs/wp2/protocol.py:72-84`; `B/robust3dgs/wp2/train.py:60-61` |

## 5. Initial point cloud

| Fact | Where |
|---|---|
| Built by the generator from the **kept training frames, the condition's own input poses X, own (perturbed) colours, clean registered depth**: every 4th pixel (`PLY_PIXEL_STRIDE 4`), depth 0.1–5 m inclusive, OpenCV back-projection `x = (u−cx)/fx·z`, `cam_to_world`, voxel 0.02 m mean (round-half-up colours), cap 300 000 with `default_rng(0)` then sorted; × T (float32); built twice, bytes must match | `W2/v2_cond.py:78-111, 356-367`; constants `W2/tum_lib.py:25, 36, 38-41`; `backproject`/`cam_to_world`/`voxel_downsample_mean`/`cap_points` `W2/tum_lib.py:272-289, 303-325` |
| Constants recorded in each `CONDITION_MANIFEST.json` `pointcloud.constants`; negative-control hook `ply_poses=clean` only in `selftest_*` groups | `W2/v2_cond.py:283-292, 412-416` |
| Loaded by the dataparser (`load_3D_points=True`, `ply_file_path`) as splatfacto's seed points; × scale s | `B/robust3dgs/methods/config.py:33`; `NS/nerfstudio/data/dataparsers/nerfstudio_dataparser.py:352-354, 422-456` |
| One point cloud per condition folder → shared by every method and seed of that folder | `W2/v2_cond.py:12-13` |

## 6. SIFT matching (`B/robust3dgs/v2/matches.py`; the plan's "`v2/matches.py`")

| Fact | Where |
|---|---|
| Location: `B/robust3dgs/v2/matches.py` (module `robust3dgs.v2.matches`); CLI `build --cache-dir --cond`, `key --cond`, `inspect --cache-dir --key`; CPU only, reads only training images (no pose) | `matches.py:1-16, 338-358` |
| Features: `cv2.SIFT_create()` defaults on `RGB2GRAY` of the PNG; returns sub-pixel `xy`, descriptors, stats | `matches.py:29, 93-103` |
| Matching: brute-force L2 `knnMatch k=2` both ways, ratio test on a→b (**0.75** in v2's `PARAMS`; the function takes `ratio` as an argument) + mutual nearest neighbour | `matches.py:30, 106-118` |
| v2 pair filter (not wanted by plan §4.2): F-RANSAC 1.5 px (seed `20261214 + pair_index`), ≥ 32 F-inliers, ≥ 4 of 4×4 cells each, cheirality ≥ 50 %, median parallax ≥ 0.5°; candidates gaps 1/3/10 | `matches.py:29-35, 78-84, 126-170` |
| Cache: `<cache-dir>/<key>/matches.npz` (`names`, `png_sha256`, `K`, `wh`, `pairs [i,j,gap]`, `inl_offsets`, `inl_a`, `inl_b` = **F-inlier pixel coordinates of kept pairs only**, per-frame stats, `cand` table) + `meta.json` (+ `npz_sha256`); key = sha256 of (names, PNG sha256, K, w×h, PARAMS); `index.json` maps conditions to keys. **No descriptors, no ratios, no depth, no rejected matches are stored** | `matches.py:60-75, 173-223, 268-300` |
| v2 caches on tool: `wp4v2/outputs/match_cache/` | `F2/wp4v2_queue.py:93` (`<OUT>/match_cache`), `OUT` = `F2/env.sh:4` |
| Frame order = time order of the `<seconds>.png` stems; K from `transforms.json` `fl_x, fl_y, cx, cy` | `matches.py:56-68` |

## 7. Split, intrinsics, depth

| Fact | Where |
|---|---|
| `D/<scene_dir>/split.json` (`frames[].split`, `c2w_cv`, `rgb`, `depth`, `rgb_ts`, `depth_ts`, `gt_ts`, `intrinsics`; locked by `split.lock.json`): **fr1 215/36/36, fr3 186/31/32** (train/val/test) | `s00_env_facts.txt`; `W2/v2_common.py:486-497`; 215/186 also `data/exp1_inventory.tsv` col `n_train` |
| fr1 images are **undistorted + cropped** (TUM fr1 K = 517.3 516.5 318.6 255.3, D = 0.2624 −0.9531 −0.0054 0.0026 1.1633; `getOptimalNewCameraMatrix(alpha=0)`, RGB bilinear, **depth nearest**), output intrinsics fx 546.7549413076727, fy 543.0868636620319, cx 320.084442624896, cy 251.85480117342556, **639×479**; fr3: fx 535.4, fy 539.2, cx 320.1, cy 247.6, 640×480 (no undistortion) | `W2/s03_10_prepare_scene.py:87-107, 175-200, 226`; `W2/v2_common.py:62-63`; `W2/tum_lib.py:27`; values `s00_env_facts.txt` |
| The same intrinsics are written to every condition's `transforms.json` (`fl_x, fl_y, cx, cy, w, h`, `PINHOLE`, no distortion keys) | `W2/v2_cond.py:267-269`; check `W2/s03_70_check_condition.py:6-7` |
| Depth = TUM registered depth PNG (uint16), **5000 = 1 m, 0 = invalid**; valid 0.1–5 m for the point cloud; RGB↔depth association `|dt| < 0.02 s` greedy one-to-one (and RGB↔GT `< 0.02 s`) | `W2/tum_lib.py:25, 29-30, 36`; `W2/s03_10_prepare_scene.py:25-33`; scorer `B/robust3dgs/wp2/protocol.py:22, 363-364` |
| Clean frames: `D/<scene_dir>/frames/{rgb,depth}/<ts>.png`; condition `transforms.json` references them as `../../frames/…` (perturbed RGB lives in the condition folder) | `W2/v2_cond.py:7-14, 242-266` |

## 8. Historical models for experiment 1 (summary; table `data/exp1_inventory.tsv`)

Made on tool by `scripts/s00_inventory.py` (read only; log `remote-mirror/logs/env/s00_inventory.log`).

| Item | Result |
|---|---|
| Models fixed / H / HE × fr1, fr3 × k1, k2 × Clean, Rotation L5, Translation L5, Scale L4, Yaw L4, Exposure L5 | **72 / 72 present, 0 missing** (24 per method); all from bundle d, `train_exit 0`, no record problems, `slim.ckpt` sha256 = `run_meta.json` `slim_sha256`, step 29999, one `config.yml` each |
| `eval_v2/val_record.json` | 72 / 72 (`val_summary` `checks_pass` true in all); `sealed_v2/test_record.json` 72 / 72 (test already scored once in v2) |
| fixed: `P_used == P_input` bitwise | 24 / 24 (U = T = R = S expected for fixed, plan §2.3) |
| Exports | 0 / 3000 / 9000 / 18000 / 30000 in all 72 |
| Units | metric m, OpenCV c2w; scene GL via `norm.json` T and s (s = `norm_scale` column) |

## 9. Seeds k3–k5 and first-frame errors

| Item | Result (evidence) |
|---|---|
| Condition folders ending `_k3/_k4/_k5` (WP2 tool, va archive, round 1, WP4 v2, WP2 attempt 1, Replica archive) | only `fr1_exposure_0p129ev_k3`, `fr1_noise_1p51dn_k3`, `fr1_pose_rot_0p0263deg_k3`, `fr1_pose_trans_0p0221cm_k3`, `fr3_exposure_0p105ev_k3` (tool; the va archive has the same minus `fr1_pose_trans_0p0221cm_k3`); **no k4, no k5**; **no collision** with the 18 planned v3 names (`fr{1,3}_pose_rot_<L5>_k{3,4,5}`, `…_pose_trans_<L5>_k…`, `…_pose_rot_2deg__pose_trans_3cm_k…`) — `data/k345_occupancy.json` |
| Run folders with k3/k4 (WP2 training seeds, not condition seeds) | WP2 tool: `fr1_clean_k3/k4_fixed__xhost`, `fr3_clean_k3/k4_fixed__xhost`, `fr3_drift_scale_0p0583pct_k3_fixed` + the 5 k3 conditions' `_fixed`; va archive also `fr{1,3}_clean_k{3,4}_{fixed,so3}`; none in WP4 r1 / v2 (`k345_occupancy.json` `run_folders`) |
| First training frame input error, drift conditions (Scale L4, Yaw L4, both scenes) | **0 (bitwise `c2w_input[0] == c2w_clean[0]`)** in all drift folders; also Clean and Exposure (`data/drift_first_frame.json`; same in `logs/env/s00_offset_check.txt`) |
| First frame, pose conditions | rot: fr1 k0/k1/k2 2.033° / 1.114° / 4.383°, fr3 7.630° / 6.737° / 1.613° (centre 0); trans: fr1 3.224 / 3.494 / 10.160 cm, fr3 20.287 / 13.382 / 7.545 cm (rotation 0) (`drift_first_frame.json`) |
