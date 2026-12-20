# Per-image trust regions in the VAMR 3DGS pipeline: local code integration, timing options, cost and evaluation (implementation feasibility, 2026-12-20)

Path legend. Link text uses these short names; link targets are full paths or GitHub URLs. Line numbers are for the files as they were on 2026-12-20.
- PILOT = `F:/ETH/Vision Algorithm/3DGS` (round-1 pilot: `HANDOFF.md`, `formal/`, `prelim/`, `docs/handoff/`)
- V3 = `F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct` (round 3: `docs/results.md`, `refine-logs/`, a mirror of the JSON records in `outputs/`)
- B3 = `V3/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS` (the code of every round-3 run). It contains rounds 1 and 2's `robust3dgs/methods`, `wp2` and `v2`, plus `v3`.
- B1 = `.../experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS` (round 1). B2 = `.../experiments/wp4-v2-pose/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS` (round 2).
- NS = nerfstudio at commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`, the v1.1.5 tree used on the GPU host. GS = gsplat tag `v1.4.0`. I read both from GitHub at that commit and tag.
- "Computed here" means I computed the number on 2026-12-20 from the locally mirrored round-3 JSON records (read-only). These are scorer-side numbers and some use GT. They are for analysis only and are never an input to a method.

## 1. Round-1 pilot: how conditions are built, how training is launched and evaluated, and which pilots already touched masks, depth or pose consistency, or image quality

### Takeaway
Round 1 wraps the project's own Nerfstudio method `robust-splatfacto` in the WP2 protocol. Conditions come read-only from the WP2 v2 generator. Training runs `robust3dgs.wp2.train` → `ns-train robust-splatfacto` with flags from a methods YAML. Evaluation runs `robust3dgs.wp2.evaluate` and gives GT-aligned, local, localw and TTO scores on val. **No pilot ever computed a per-pixel trust mask.** The closest precursors are:
- a per-frame sharpness weight (`blur_weight`);
- the depth-validity masks inside the optional depth loss and inside the scorer's depth support;
- the E0 depth-only pose BA. Its projective-association and point-to-plane code is a ready basis for a depth-consistency mask. Its outcome is a warning: on TUM, depth-consistent poses rendered about 2.6 dB worse than clean.

### Cited Findings
- **Orchestration.** `formal.py` does plan / preflight / prepare / run / status / controls. It only reads the WP2 workspace, never opens `sealed/`, and evaluates val only.
  - Stages: A = controls; B = rescore WP2's fixed/so3; C = main method `so3hi_exp_linear` on 8 kinds × 6 levels + clean, both scenes; D = ablations; E/F/J are optional.
  - `so3hi` = pose lr 1e-3 instead of nerfstudio's 1e-4. At 1e-4 a pose can move at most about 5 cm / 2° over a whole run.
  - Sources: [PILOT formal/formal.py:1-31, 47](<F:/ETH/Vision Algorithm/3DGS/formal/formal.py>), [PILOT formal/README.md §2, §4](<F:/ETH/Vision Algorithm/3DGS/formal/README.md>)
- **Launch scripts.**
  - `env.sh` sets the WP2 workspace (read-only), `OUT`, `REPO` (the bundle), env `nerfstudio_wp2`, allowed GPUs, 8 CPU threads and a local scratch disk — [PILOT formal/env.sh](<F:/ETH/Vision Algorithm/3DGS/formal/env.sh>)
  - `run.sh` activates the env and sets `TORCH_EXTENSIONS_DIR` and the thread limits. It then either runs a 200-step smoke (`robust3dgs.wp2.train … --method so3hi_exp_linear --max-iters 200`, then `robust3dgs.wp2.evaluate --no-tto`) or runs `formal.py run --stage S --gpu G` — [PILOT formal/run.sh](<F:/ETH/Vision Algorithm/3DGS/formal/run.sh>)
  - `make_bundle.sh` packs the repo working tree and the formal scripts with `MANIFEST.sha256` and `CODE_VERSION.txt` — [PILOT formal/make_bundle.sh](<F:/ETH/Vision Algorithm/3DGS/formal/make_bundle.sh>)
- **One run.** `robust3dgs.wp2.train --wp2-root --out --scene --cond --k --method`, then `robust3dgs.wp2.evaluate --wp2-root --run-dir` — [PILOT formal/formal.py:417-441](<F:/ETH/Vision Algorithm/3DGS/formal/formal.py>)
  - The train wrapper adds the nerfstudio-data arguments. It adds `--depth-unit-scale-factor 1/5000` only when a method uses depth files (TUM PNG: 5000 = 1 m) — [B3 robust3dgs/wp2/train.py:60-67](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/wp2/train.py>), [B3 robust3dgs/wp2/protocol.py:22](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/wp2/protocol.py>)
- **How conditions are built** (WP2 v2 generator: `s03_60_make_condition.py` → `v2_cond.build_condition`) — [V3 refine-logs/SOURCE_FACTS.md §2, §4, §5](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/SOURCE_FACTS.md>)
  - Pose kinds: rot `R' = R·Exp((l/√3)z)` in the camera frame; trans `C' = C + (l/√3)z`.
  - Seeded PCG64 streams.
  - Outputs per condition: `transforms.json`, `sparse_pc.ply`, `pert.npz`.
  - The initial cloud is back-projected from the kept training frames with the condition's input poses and clean registered depth: stride 4, 0.1–5 m, 2 cm voxel, ≤ 300 000 points.
  - The dataparser's auto orient / centre / scale is switched off (normalisation is done by the generator).
- **Round-1 decision rules.**
  - A method wins only with ≥ 0.2 dB, the same sign in every seed and in both scenes. A tie goes to the method with the fewest parameters.
  - Drift: ATE margin 0.2 cm.
  - Side effect: a drop of more than 0.1 dB below fixed on clean or on kinds the method does not target.
  - Main score: local PSNR, paired per view. `--score localw` is the alternative.
  - Sources: [PILOT formal/analyze.py:1-16, 35](<F:/ETH/Vision Algorithm/3DGS/formal/analyze.py>), [PILOT formal/README.md §6](<F:/ETH/Vision Algorithm/3DGS/formal/README.md>)
- **Round-1 scores** — [PILOT HANDOFF.md:102, 248, 271](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>), [PILOT formal/README.md §7](<F:/ETH/Vision Algorithm/3DGS/formal/README.md>)
  - `aligned`: global SE(3) to the clean training poses.
  - `local`: held-out pose from the two time-adjacent training frames, P_k Q_k⁻¹ G.
  - `localw`: about 5 frames, weighted.
  - `tto`: test-time pose optimisation, a diagnostic.
- **E0 depth-only pose BA** (`prelim/depth_pose_ba.py`) — [PILOT prelim/depth_pose_ba.py:1-12, 48-66, 77-80, 146-179](<F:/ETH/Vision Algorithm/3DGS/prelim/depth_pose_ba.py>)
  - Per-frame right-multiplied ξ_i.
  - Residuals: point-to-plane distance of frame i's depth points to frame j's depth surface, found by projective association.
  - Gaps 1,2 (or up to 32), Huber loss with 1 cm default, weak prior to the input poses, optional RGB–depth time compensation.
  - Valid depth 0.1–4 m, target stride 4, source stride 12.
  - It reports ATE/RPE against the clean poses, so it reads GT as written.
- **E0 results** — [PILOT HANDOFF.md:84-88, 111-113](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)
  - On clean, depth-based and RGB-based (SO3xR3) rotation corrections correlate at 0.79.
  - Short gaps plus a 5 cm / 2° prior remove jitter but not drift.
  - Long gaps plus a loose prior remove drift_scale but leave a 1.7 cm / 2.2° low-frequency bias against GT.
  - Mapping with the depth-refined poses ("dba") gives local 19.72–19.77 / tto 22.01–22.08 for every source condition, about 2.6 dB below clean fixed. In the handoff's words, "only depth-consistent poses are photometrically inconsistent". Hypothesised causes: depth–RGB registration, planar degeneracy, loose prior.
- **Image-quality checks** — [PILOT prelim/brightness_check.py:1-5](<F:/ETH/Vision Algorithm/3DGS/prelim/brightness_check.py>), [PILOT prelim/blur_reference_check.py:1-7](<F:/ETH/Vision Algorithm/3DGS/prelim/blur_reference_check.py>), [PILOT prelim/val_motion.py:1-5](<F:/ETH/Vision Algorithm/3DGS/prelim/val_motion.py>), [PILOT HANDOFF.md:104, 114, 233](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)
  - `brightness_check.py`: render-vs-photo luminance in EV.
  - `exposure_gain_check.py`: learned vs injected gains correlate at 0.967 with slope 0.99.
  - Real auto exposure in TUM fr1: learned gain SD 0.30 EV on clean, lag-1 autocorrelation 0.95.
  - `blur_reference_check.py`: TUM val photos carry about 16 ms of real motion blur.
  - `val_motion.py`: splits val by camera speed.
- **Per-frame reliability weighting already exists.** `sharpness` = Laplacian variance relative to the median of the temporal neighbours, clipped to [0,1]. `blur_weight` multiplies `main_loss` by `(1−s)+s·rel`, normalised to mean 1 — [B3 robust3dgs/methods/data.py:52-84, 241-249](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/data.py>), [B3 robust3dgs/methods/model.py:93-100, 278-280](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)
  - Smoke result: the score separates blurred frames, but PSNR is unchanged (15.5 vs 15.6) — [B3 SUMMARY.md:59](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/SUMMARY.md>)
- **Depth loss.** L1 on pixels with sensor depth > 0 — [B3 robust3dgs/methods/model.py:261-271](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)
  - Depth L1 fell from 0.68 to 0.18 m with PSNR unchanged — [B3 SUMMARY.md:53](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/SUMMARY.md>)
  - Paired `so3_depth − so3` on drift_scale: tto +0.15 ± 0.06 dB, better on 28/36 views — [PILOT HANDOFF.md:106](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)
- **BAD-Gaussians control.** Deblurring, not masking: `bad_plugins/bad_nodeblur.py` plus the exporter `bad_export.py`. On blur L6 it recovers about 3/4 of the sharpness loss by LPIPS — [PILOT prelim/bad_export.py:1-12](<F:/ETH/Vision Algorithm/3DGS/prelim/bad_export.py>), [PILOT HANDOFF.md:177](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)
- **Handoff scripts** (`docs/handoff/scripts`: `so3_diag.py`, `so3_diag2.py`, `norm_from_input.py`, `blur_times.py`, `check_bundle.sh`, `md_to_html.py`) are pose or exposure diagnostics. None computes masks — [PILOT HANDOFF.md §8 (L379 ff.)](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)

### Inferences
- E0's association, point-to-plane and Huber code can be ported to build a GT-free depth-consistency mask for option (b). Its GT reporting must be removed first: as written it reads clean poses and would fail the round-3 access check (N1).
- The pilot identifies two TUM-specific sources of "untrustworthy" pixels that do not depend on the injected pose errors: auto exposure and real motion blur. Both act per frame rather than per pixel, and exposure is already handled by a per-image gain. So a trust mask has to justify itself against pose-induced inconsistency, not against these.
- Earlier "reliability" switches (depth loss, blur weighting) moved PSNR by ≤ 0.15 dB. That is the order of effect to expect from soft reweighting, which is below round 3's 0.3 dB decision threshold.

### Gaps
- No pilot measured where photometric residuals fall in training views, or what fraction of pixels a mask would remove. There is no prior for the kept fraction.
- I found no 30k-step real-data run of `blur_weight` in round 1, only the smoke in SUMMARY.md.

## 2. Round-3 code (and round 1–2 code): which intermediate data could define trust without new GPU work, where a mask can enter training, and what the no-GT sandbox rules imply

### Takeaway
Round 3 already produces, on CPU and without GT, almost everything a trust region needs:
- a per-scene SIFT cache with all mutual-ratio matches and their registered depths;
- a deterministic 3D RANSAC per edge (inlier sets can be recomputed; only their counts are saved);
- per-edge pose-graph residuals and IRLS weights;
- the corrected trajectory Y;
- the registered depth of every training frame, in the frame pool that the sandbox can see.

A mask can enter training in two ways:
- nerfstudio's `mask_path`: binary PNGs, which means new files inside the N2 allow-listed package;
- the project's own hooks, `RobustDataManager._load_images` and `RobustSplatfactoModel.get_loss_dict`. These already carry per-frame weights, and this route needs no package change under N1/N2.

Under N1, masks must be computed inside a sandboxed P-solve or P-map process from training frames, X/Y and the match cache only. R9 edge diagnostics and any `eval_v3` output are off-limits.

### Cited Findings
#### 2.1 Roles, sandbox, packages, launch
- **N1 roles:**
  - P-gen: generator and packager; may read GT; never part of a method.
  - P-solve: SIFT, RANSAC, pose graph, cloud from Y.
  - P-map: 3DGS training and delivery.
  - P-score: may read GT; starts only after `delivery.json` exists.

  P-solve, P-map and P-est run under `bwrap` with an empty root and `strace`. `check_access.py` fails a run on any path outside the binds or on a deny pattern: `split.json`, `norm.json`, `pert.npz`, `pert_stats.json`, `CONDITION_MANIFEST.json`, `groundtruth`, `/score/`, `sealed`, `eval_v2`, `eval_v3`, `wp2v2`, `wp4v2/outputs`, or any val/test frame name — [V3 refine-logs/DECISIONS.md:57](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>), [B3 robust3dgs/v3/check_access.py:1-30, 42-44](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/check_access.py>)
- **Read-only binds of P-map:** env, code bundle, package `train/`, the scene's training-frame pool, the nerfstudio tree, the torch-extension cache. P-solve also gets the match cache read-only — [B3 robust3dgs/v3/sandbox_v3.py:141-150](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/sandbox_v3.py>)
  - P-map = `pmap_inner --spec`, run through `SV.run("P-map", …)` — [B3 robust3dgs/v3/train_v3.py:236-241](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/train_v3.py>)
- **N2 package:**
  - `frames_train/{rgb,depth}` holds byte copies of the training frames only.
  - `<cell>/train/` holds exactly `transforms.json`, `X.npz`, `norm_cell.json`, `sparse_pc.ply`, `PKG_MANIFEST.json` (plus `Y.npz` for a Y package), with no symlink. `val_filenames = test_filenames = [first training frame]`.
  - `verify_pkg` rejects any other file.
  - Sources: [V3 DECISIONS.md:58](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>), [B3 robust3dgs/v3/proto.py:27-29](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/proto.py>), [B3 robust3dgs/v3/package.py:1-21, 417-442](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/package.py>)
- **`transforms.json` already lists `depth_file_path` for every training frame** (registered depth in the pool) — [B3 robust3dgs/v3/package.py:86-98](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/package.py>)
- **v3 training command:** `ns_train_v3` → `ns-train robust-splatfacto`, method flags, eval steps 1e9 (D10), v2 record dir, then `nerfstudio-data --data <pkg>/train --orientation-method none --center-method none --auto-scale-poses False --scale-factor s` — [B3 robust3dgs/v3/train_v3.py:120-139](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/train_v3.py>), example [V3 outputs/fr1/runs/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/pmap_spec.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/runs/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/pmap_spec.json>)
  - There is **no `--depth-unit-scale-factor`**, and nerfstudio's default is 1e-3 — [NS nerfstudio_dataparser.py L74](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/dataparsers/nerfstudio_dataparser.py#L74)
- **Methods:**
  - `frozen` = exposure linear (reg 1.0), cameras off.
  - `nf` = split SO3xR3, lr 1e-3, plus exposure.
  - `robust` = frozen flags on a Y package.
  - `robust_nf` = nf flags on Y.
  - Sources: [B3 configs/wp4v3/methods.yaml:11-15](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/configs/wp4v3/methods.yaml>), [V3 DECISIONS.md:62](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
- **P-map record checks:** exports at 0/1/5/10/30/100 %; frozen cameras must stay exactly at the input; lock check — [B3 robust3dgs/v3/pmap_inner.py:1-19, 48-96](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/pmap_inner.py>), [B3 robust3dgs/v3/proto.py:31](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/proto.py>)
- **Precedent for a minimal training-loop patch: the N12 first-frame lock.**
  - It subclasses the split camera optimiser.
  - It puts a mask tensor into `pose_adjustment`.
  - It registers gradient hooks on `pose_trans` / `pose_rot` that multiply their gradients.
  - It is installed by `ns_train_v3 --lock-first-frame` before the model is built.
  - Sources: [B3 robust3dgs/v3/lock.py:1-45](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/lock.py>), [B3 robust3dgs/v3/ns_train_v3.py:20-58](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/ns_train_v3.py>)

#### 2.2 Intermediate data that already exist (GT-free unless stated)
- **v3 match cache** (per scene, training frames only, built inside the P-solve sandbox). For every candidate edge (i, i+g), g ∈ {1, 3, 10}, it stores:
  - `m_`: mutual-ratio match indices (ratio 0.8);
  - `uvi_`, `uvj_`: pixel coordinates;
  - `di_`, `dj_`: depth at both ends (nearest pixel, /5000);
  - `ratio_`: Lowe ratio;
  - `cand_`: valid-depth candidates;
  - `samp_`: the ≤ 128 grid sample;
  - plus `pairs` and the per-frame keypoint count `n_kp`.

  Sources: [B3 robust3dgs/v3/match_v3.py:1-16, 122-178](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/match_v3.py>), [V3 DECISIONS.md:40, 72](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
  - Host location: `wp4v3/outputs/match_cache_v3/<key>/`.
  - Built once per scene in 10.16 / 10.84 s wall (one record: 96.8 s CPU) — [V3 docs/results.md:677-679](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>), [V3 outputs/fr1/traj/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/cost.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/traj/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/cost.json>)
- **3D RANSAC per edge** — [V3 DECISIONS.md:74](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>), [B3 robust3dgs/v3/ransac.py:54, 63-98](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/ransac.py>), [B3 robust3dgs/v3/solve.py:76-83](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/solve.py>)
  - 3-point Kabsch, 512 iterations, inlier if ≤ 0.05 m; accept with ≥ 16 candidates and ≥ 16 inliers.
  - RNG: `SeedSequence([20261216, scene_id, k, i, j])`.
  - `ransac()` returns the inlier indices (`"inliers": np.nonzero(inl)[0]`). But `solve.py` saves only `n_inliers` per edge to `edges_solve.npz`, together with `pairs`, `accepted`, `reason`, `Z`, `n_matches`, `n_candidates`, `n_sampled`.
- **Condition independence.** Images are the same in every new condition. So within one (scene, k), the grid sample and the RANSAC draws are identical across conditions ("common random numbers") — [V3 DECISIONS.md:61](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>), [V3 docs/results.md:324-326](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Pose-graph outputs:**
  - `Y.npz` (metric OpenCV c2w), `edge_summary.json`, `components.json`, `sparse_pc_Y.ply`.
  - `solve_record.json`, whose `edge_residuals_final` holds `[i, j, r, IRLS weight]` per accepted edge. r is the norm of the SE(3) log, normalised by 5 cm / 3° (Huber δ = 1).
  - Sources: [B3 robust3dgs/v3/solve.py:69-124](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/solve.py>), [B3 robust3dgs/v3/pose_graph.py:262-268](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/pose_graph.py>), [V3 DECISIONS.md:75-77](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
  - Only the JSON files are mirrored locally (`V3/outputs/{fr1,fr3}/traj/*/`). `Y.npz`, `edges_solve.npz`, the match caches and `slim.ckpt` are not local (a `find` for `*.npz` under `V3/outputs` found none). They live on the host under `/data/vamr/wp4v3/…`, per the run specs — [V3 outputs/fr1/runs/…_k3_robust/pmap_spec.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/runs/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/pmap_spec.json>)
- **Edge statistics.**
  - fr1 Mixed k3 Robust: 631 candidate edges, 561 accepted. Rejected: 16 for few candidates, 54 for few inliers. Accepted by gap: g1 212/214, g3 208/212, g10 141/205 — [V3 outputs/fr1/traj/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/edge_summary.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/traj/fr1_pose_rot_2deg__pose_trans_3cm_k3_robust/edge_summary.json>)
  - Pooled over seeds: 88.9 % accepted in fr1, 77.8 % in fr3. GT-side (R9) median error of accepted edges: 1.618 cm / 0.852° (fr1), 1.561 cm / 0.581° (fr3) — [V3 docs/results.md:319-323](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Computed here** from `edge_residuals_final` in the 12 `solve_record.json` files (fr1/fr3 × Clean/Mixed × k3–k5), files [V3 outputs/{fr1,fr3}/traj/*_robust/solve_record.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/traj/fr1_clean_k3_robust/solve_record.json>):

  | Statistic (normalised units) | Range over the 12 runs |
  |---|---|
  | Median post-solve edge residual | 0.185–0.205 |
  | p90 edge residual | 0.418–0.435 |
  | Share of edges above the Huber threshold (r > 1) | 0.2–1.1 % |
  | Per-frame mean residual: median | 0.20–0.23 |
  | Per-frame mean residual: p90 | 0.36–0.40 |
  | Per-frame mean residual: max | 0.58–0.88 |

  No frame is isolated. Clean and Mixed of the same seed have the same 561 (fr1) / 422–424 (fr3) accepted edges.
- **Registered depth.** Every training frame's TUM uint16 depth (5000 = 1 m, 0 = invalid) is in the pool. On fr1 it is nearest-resampled to the undistorted 639×479 RGB — [B3 robust3dgs/v3/package.py:1-21](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/package.py>), [V3 SOURCE_FACTS.md §7](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/SOURCE_FACTS.md>)
- **Exposure gains** exist only inside or after training: `exposure_log_gain [N,1]`, natural log, init 0. There is no pre-mapping estimate — [B3 robust3dgs/methods/model.py:124-126, 225-237](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)
- **Round-2 data.**
  - The v2 cache stores only F-RANSAC inlier pixel coordinates of kept pairs (ratio 0.75) — [V3 SOURCE_FACTS.md §6](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/SOURCE_FACTS.md>)
  - It lives under `wp4v2/outputs`, which is a deny pattern for P-solve and P-map — [B3 robust3dgs/v3/check_access.py:21-23, 42-44](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/check_access.py>)
  - The v2 epipolar term is a precedent for an in-training loss that reads a match cache through datamanager metadata — [B3 robust3dgs/methods/model.py:157-171, 286-319](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>), [B3 robust3dgs/methods/data.py:176-188](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/data.py>), [B2 robust3dgs/v2/epipolar.py:1-9](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v2-pose/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS/robust3dgs/v2/epipolar.py>)
- **Round 3 planned a per-match trust and never ran it.** Step 3b would replace RANSAC by a small cross-scene network that outputs a sigmoid confidence per match. It did not run because G2 found a shortcoming only on Clean — [V3 refine-logs/WP4_v3_Plan.md:234, 332](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/WP4_v3_Plan.md>), [V3 docs/results.md:344-348](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

#### 2.3 Where a mask can enter training
- **Route A: nerfstudio `mask_path`.**
  - The dataparser reads a per-frame `mask_path`; it must be present for every frame or for none.
  - `InputDataset.get_data` loads it with `get_image_mask_tensor_from_path`, which returns a **bool** tensor (`.bool()`, 1 channel). Its shape must equal the image.
  - `FullImageDatamanager._load_images` caches it (to GPU with the images); `next_train` copies the cached dict into `batch`.
  - Splatfacto's `get_loss_dict` then consumes `batch["mask"]`.
  - Sources: [NS nerfstudio_dataparser.py L171-188](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/dataparsers/nerfstudio_dataparser.py#L171-L188), [NS base_dataset.py L113-140](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/datasets/base_dataset.py#L113-L140), [NS data_utils.py L26-38](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/utils/data_utils.py#L26-L38), [NS full_images_datamanager.py L191-257, L343-361](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/datamanagers/full_images_datamanager.py#L191-L257), [NS splatfacto.py L707-715](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L707-L715)
  - In round 3 this means new mask files in the package or pool, so the N2 allow-list (`TRAIN_PKG_FILES`, `Y_PKG_EXTRA`), the manifest and `verify_pkg` all change — [B3 robust3dgs/v3/proto.py:27-28](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/proto.py>), [B3 robust3dgs/v3/package.py:417-442](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/package.py>)
- **Route B: project hooks.**
  - `RobustDataManager._load_images` already attaches per-image tensors (`sharpness_rel`) to each cached training dict.
  - `RobustDataset.get_metadata` already returns a per-frame `depth_image`.
  - `RobustSplatfactoModel.get_loss_dict` calls the stock loss, then rescales `main_loss` (blur weight) and adds terms (depth, exposure regulariser, epipolar).
  - `self._cam_idx` identifies the training image during training.
  - Sources: [B3 robust3dgs/methods/data.py:27-49, 233-250](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/data.py>), [B3 robust3dgs/methods/model.py:251-258, 273-290](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)
  - Any key in the cached dict reaches `batch` through the copy in `next_train` — [NS full_images_datamanager.py L352-355](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/datamanagers/full_images_datamanager.py#L352-L355)
- **The model is the same across rounds.** Round 1's `methods/model.py` differs from the round-3 bundle's only by the v2 additions (epipolar term, v2 record). Computed here by diff of [B1 robust3dgs/methods/model.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/robust3dgs/methods/model.py>) against [B3 robust3dgs/methods/model.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>). Round 1's adapter maps matrix flags to `ns-train robust-splatfacto` options — [B1 robust3dgs/adapters/robust_splatfacto.py:1-25](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/robust3dgs/adapters/robust_splatfacto.py>)

### Inferences
- **Cheapest N1/N2-compliant path for static masks (options a and b).** Compute them inside P-map when the datamanager is built, from the pool (RGB, depth) and the package's cameras (X for frozen/nf, Y for robust). This needs no package change and no new sandbox role, and the existing access checker covers it.
  - Only masks that need the match cache (RANSAC inlier/outlier evidence) must be computed in P-solve and then shipped as a package file, or else the cache must also be bound into P-map.
- **Saving RANSAC inliers is a small change.** Store the inlier indices from `ransac()` in `edges_solve.npz` as a ragged array plus offsets. Otherwise recomputing them costs about one "edge building" step (median 42.6 s per (scene, k)), because all draws are seeded.
- **Depth units.** A v3 trust variant that reads depth through nerfstudio metadata must pass `--depth-unit-scale-factor 0.0002`, as WP2's wrapper did. With the default 1e-3, `RobustDataset.depth_scale()` makes TUM depth 5× too large.
- **GT-free edge residuals vary little.** Most frames' mean residual lies between 0.2 and 0.4 normalised units, roughly 1–2 cm / 0.6–1.2°. A per-frame trust weight derived from them would be close to uniform unless the thresholds are aggressive.
- **Rejected edges mostly reflect overlap.** In fr1 Mixed k3, 64 of the 70 rejected edges are 10-frame gaps. So rejections mainly measure missing overlap, not pixel unreliability, and are a weak per-pixel trust signal.

### Gaps
- I could not verify from the local mirror whether the host still holds round 3's `Y.npz`, `edges_solve.npz`, match caches, `slim.ckpt` and per-view depth npz. These are needed to reuse round-3 baselines in paired depth comparisons, and to compute masks without re-running P-solve.

## 3. nerfstudio v1.1.5 (6b60855) / gsplat 1.4.0: what a mask does to the loss, the camera optimiser and densification; soft masks

### Takeaway
- **Loss.** A stock mask multiplies both images (`gt*mask`, `pred*mask`) before L1 and SSIM. L1 is still the mean over all pixels, so it is not renormalised by the mask area. The code itself calls the SSIM part "a little bit sketchy".
- **Camera optimiser.** The camera pose reaches the loss only through the rendered image, so the same mask also gates the pose gradient (and the per-image exposure gradient). The pose regulariser is not affected.
- **Densification** (gsplat `DefaultStrategy`). Every Gaussian with radius > 0 in the view is counted as "seen", masked or not, while its 2D gradient comes only from unmasked pixels. Masked regions therefore densify less. A Gaussian never seen in an unmasked pixel gets no gradient at all.
- **Soft masks.** File masks are always binary; soft weights need a custom tensor.

### Cited Findings
- **`get_loss_dict`** — [NS splatfacto.py L189-190, L696-743](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L696-L743)
  - `gt_img = composite(get_gt_img(image))`.
  - `if "mask" in batch: mask = _downscale_if_required(batch["mask"]); gt_img = gt_img*mask; pred_img = pred_img*mask`, with the comment "This is a little bit sketchy for the SSIM loss".
  - `Ll1 = abs(gt_img − pred_img).mean()`; `simloss = 1 − ssim(…)`; `main_loss = (1−λ)·Ll1 + λ·simloss` with λ = `ssim_lambda` = 0.2.
  - In training it adds the camera optimiser's regulariser.
- **Resolution schedule.** During training, `_downscale_if_required` uses factor 2^max(2 − step//3000, 0): 4× until step 3000, 2× until 6000, full resolution after. It averages blocks (`resize_image`, after converting to float32). So a binary mask has fractional values along region borders for the first 6000 steps — [NS splatfacto.py L111-124, L476-490](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L476-L490)
- **Pose path.** In training, `optimized_camera_to_world = camera_optimizer.apply_to_camera(camera)` → `viewmat` → `rasterization(...)`. At eval the given camera is used unchanged — [NS splatfacto.py L529-547, L601-618](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L529-L547)
  - `apply_to_camera` composes the learned adjustment with the input pose. The regulariser is 1e-2·mean‖t‖ + 1e-3·mean‖r‖ — [NS camera_optimizers.py L50-53, L155-185](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/cameras/camera_optimizers.py#L155-L185)
  - Splatfacto builds the optimiser without `non_trainable_camera_indices` — [NS splatfacto.py L286-288](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L286-L288), [NS camera_optimizers.py L95-104, L137-140](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/cameras/camera_optimizers.py#L95-L140)
- **One backward per step.** The trainer sums all loss terms and calls `grad_scaler.scale(loss).backward()` once per iteration — [NS trainer.py L497-504](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/engine/trainer.py#L497-L504), [NS base_pipeline.py L299-302](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/pipelines/base_pipeline.py#L299-L302)
- **Densification in v1.1.5 uses gsplat's `DefaultStrategy`**, not splatfacto's older refinement code — [NS splatfacto.py L28, L153-191, L315-332, L422-450, L620-623](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L315-L332), [GS strategy/default.py L138-150](https://github.com/nerfstudio-project/gsplat/blob/v1.4.0/gsplat/strategy/default.py#L138-L150)
  - Settings: `prune_opa` = `cull_alpha_thresh` 0.1, `grow_grad2d` 0.0008, `absgrad` True, refine every 100 steps from step 500 to 15000, opacity reset every 3000 steps, pause after a reset of N_train + 100.
  - `step_pre_backward` (inside `get_outputs`) retains the `means2d` gradient; `step_post_backward` runs after every iteration.
- **`_update_state`** — [GS strategy/default.py L152-201, L203-254, L264-286, L313-334](https://github.com/nerfstudio-project/gsplat/blob/v1.4.0/gsplat/strategy/default.py#L203-L254), [GS strategy/ops.py L208-225](https://github.com/nerfstudio-project/gsplat/blob/v1.4.0/gsplat/strategy/ops.py#L208-L225), [GS cuda/_wrapper.py L987-988](https://github.com/nerfstudio-project/gsplat/blob/v1.4.0/gsplat/cuda/_wrapper.py#L987-L988)
  - It takes `means2d.absgrad` (or `.grad`), scaled by width/2·n_cameras and height/2·n_cameras.
  - For every Gaussian with `radii > 0` in the view: `grad2d += ‖grad‖` and `count += 1`.
  - Grow if `grad2d/count > grow_grad2d`. Prune if `sigmoid(opacity) < prune_opa`, or if too large.
  - Reset clamps opacities to ≤ 2·`prune_opa` = 0.2 and zeroes their Adam state.
  - After `refine_stop_iter` the step returns immediately.
  - `means2d.absgrad` is *assigned*, not accumulated, in each rasterisation backward.
- **Seeds and background.**
  - Seed Gaussians start at opacity `logit(0.1)`, which is exactly the prune threshold 0.1 — [NS splatfacto.py L161, L274](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L274)
  - With background "random", training uses random background colours, and eval uses (0.149, 0.165, 0.216) — [NS splatfacto.py L300-303, L498-510](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L498-L510)
- **Soft masks.**
  - Mask files are binarised (`torch.from_numpy(np.array(pil_mask)).unsqueeze(-1).bool()`) — [NS data_utils.py L35](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/data/utils/data_utils.py#L26-L38)
  - The loss only multiplies whatever tensor arrives as `batch["mask"]`; splatfacto 6b60855 has no per-pixel weight option — [NS splatfacto.py L707-718](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L707-L718)
- **Depth in training.** Splatfacto renders depth during training only if `output_depth_during_training` is set — [NS splatfacto.py L588-591](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L588-L591). The project sets it when its depth loss is on — [B3 robust3dgs/methods/model.py:121-122](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)

### Inferences
- **Hard mask, gradients.** A masked pixel sends exactly zero gradient to the Gaussians, the pose (NF) and the exposure gain.
  - The frame's loss also shrinks by its kept fraction (no renormalisation), which acts as an implicit per-frame down-weighting.
  - For a soft mask, L1 becomes Σw|e|/N. SSIM on w-scaled images is not a weighted SSIM.
  - Option: a weighted L1 normalised by Σw, with SSIM kept on unmasked images or computed as a per-pixel SSIM map.
- **Hard mask, densification.**
  - Gaussians that cover both trusted and untrusted pixels are densified less, because their average gradient is diluted.
  - Gaussians seen only in untrusted pixels keep their seed colour, scale and opacity. They sit exactly at the prune threshold; whether they are pruned at the first refinement depends on the float32 rounding of sigmoid(logit(0.1)) against 0.1. This is borderline and should be checked in a smoke.
  - A region masked in **every** view therefore renders as faint seed points or as the eval background colour at test time. Because the round-3 scorer uses full images, that costs PSNR.
- **Gaussian-only gating needs a code change.** The stock path has a single backward, so the pose and the Gaussians cannot see different pixel weights. Two gradient paths are required (see §4 c2).
  - If two backward passes are made with `retain_graph`, the pass that runs **last** determines `means2d.absgrad`, and therefore which pixels drive densification.

### Gaps
- No measurement exists of the per-step cost of a second rasteriser/projection backward on the RTX 4060 Ti for these scenes (~0.19–0.23 M Gaussians).

## 4. Timing options (a) before pose correction, (b) after Robust's pose graph, (c) jointly during training: concrete variants, minimal code changes, CPU/GPU cost

### Takeaway
All three timings can be implemented in the round-3 pipeline with small, local code changes. They differ in which signals are valid.
- **(a) Before correction.** Only pose-independent cues are valid: saturation, blur, and 3D-RANSAC outlier evidence from matches plus depth. These are identical in every condition of a scene, so they cannot respond to the injected pose errors.
- **(b) After Robust's pose graph.** This is the cheapest experiment: a static mask, about 1 min of CPU per cell, applied with frozen cameras. But Y is internally consistent with its own depth edges. A depth-consistency mask would therefore keep almost every pixel, and a colour-consistency mask would mostly remove textured edges.
- **(c) Jointly.** Residual-based masks in NF should gate only the Gaussian update. This is the only variant whose per-step training cost rises.

Recommendation (inference):
- Run (b) first, as a composition a∧b for Robust, with two controls: a random block mask and a per-frame weight.
- Run (c) only with Gaussian-only gating, and analyse it with O12-style rigid re-anchoring.
- Do not use (a) alone as a robustness method.

### Cited Findings
- **Pose-error levels of the conditions:** Rotation L5 = 7.34° (fr1) / 4.44° (fr3) RMS; Translation L5 = 7.46 / 12.6 cm; Mixed = 2° + 3 cm. Intrinsics: fx ≈ 546.8 (fr1), 535.4 (fr3) — [V3 DECISIONS.md:60, 63](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>), [V3 SOURCE_FACTS.md §4, §7](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/SOURCE_FACTS.md>)
- **Same images, same draws.** Pose conditions keep clean RGB, so within a (scene, k) the grid samples and RANSAC draws are the same in every condition — [V3 DECISIONS.md:58, 61](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
- **Robust's CPU solve per run** (medians) — [V3 docs/results.md:677-680](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

  | Step | Wall time |
  |---|---|
  | Whole solve | 67.7 s |
  | Edge building | 42.6 s |
  | Pose graph | 12.3 s |
  | Cloud | 10.8 s |
  | Match cache (once per scene) | 10.16 / 10.84 s |
- **Training cost** — [V3 docs/results.md:647-680](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
  - P-map wall medians: Frozen 471.0 s, NF 496.6 s, Robust 475.3 s.
  - Peak VRAM: 758–1324 MB allocated (of 16 GB).
  - Step s06: 84 trainings plus val scoring took 11.44 GPU h.
- **Pose optimisation on top of Y** (Robust+NF − Robust, Mixed): −0.072 dB (fr1) / −2.113 dB (fr3); verdict unstable, fr3 worse — [V3 docs/results.md:261](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Reusable code:**
  - E0 association and point-to-plane residual — [PILOT prelim/depth_pose_ba.py:48-66, 146-179](<F:/ETH/Vision Algorithm/3DGS/prelim/depth_pose_ba.py>)
  - Per-frame weight template — [B3 robust3dgs/methods/model.py:278-280](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)
  - Gradient-hook template on the pose parameters — [B3 robust3dgs/v3/lock.py:29-40](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/lock.py>)
  - Differentiable access to the current refined training cameras (`epipolar_pose`) — [B3 robust3dgs/methods/model.py:297-303](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>)

### Inferences
All designs below are proposals. Thresholds are examples and must be frozen before any run.

#### Shared plumbing (needed by every option)
1. **Datamanager** (`methods/data.py`): add config fields `trust: off|file|ycons|sat` and `trust_file`. In `_load_images` (L233-250), attach to each cached training dict either:
   - `c["mask"]` (bool [H,W,1]) for the stock path, or
   - `c["trust"]` (uint8 or float16 [H,W,1]) for soft weights.

   Record per-frame kept fractions and a sha256 of the mask array in the run record (`v2rec/` and `record_check.json`).
2. **Model** (`methods/model.py`): add a config field `trust_mode: off|stock|weighted|gauss_only`. In `get_loss_dict` (L273-290), either leave the stock behaviour (`batch["mask"]`), or rebuild `main_loss` as (1−λ)·Σw|e|/Σw + λ·(1−SSIM(full)).
3. **CLI and methods file:** add `cli.py` flags (pattern of L151-181) and new keys in a methods file for the new round.
4. **Tests:**
   - With trust off, the config must equal the round-3 config (pattern of `tests/test_v2_config_equiv.py`).
   - An all-ones mask must reproduce the stock loss numerically.
   - fr1 masks must be 639×479.
5. **Size:** about 60–100 lines plus tests.

#### (a) Before pose correction: "TR-a", a pose-independent distrust map
- **Signals:**
  - Saturation: any channel ≥ 250 or all channels ≤ 5.
  - Optional per-pixel blur: local Laplacian energy relative to the temporal neighbours, a pixel-level version of the existing per-frame sharpness.
  - 3D-RANSAC outlier evidence. For each accepted edge, recompute the deterministic RANSAC on the ≤ 128 sampled matches, or read saved inliers. Outlier keypoints vote "distrust" through a Gaussian kernel (σ ≈ 16 px) in both frames; inliers vote "trust". Then trust = 1 − clip(D_out − D_in, 0, 1).
- **Default trust = 1** where there is no evidence. Never distrust a pixel just because it is textureless or has invalid depth (see §6, coverage risk).
- **Where:**
  - Match-based part: a new module (e.g. `robust3dgs/v3/trust_v3.py`) called from `solve.py` after `edge_estimates` (L66-69). It uses the raw cache arrays (`uvi_/uvj_/cand_/samp_`) and `ransac()` inliers, and writes `trust_a.npz` into the trajectory folder. The packager copies it into the package, which needs an allow-list entry. For Frozen/NF, an N-package variant is needed as well.
  - Saturation/blur-only part: compute in P-map at datamanager init, with no package change.
- **Cost:**
  - CPU: about 43 s per (scene, k) if RANSAC is recomputed, or about 0 s if `solve.py` saves the inliers; plus a few seconds of kernel splatting.
  - The mask is condition-independent, so it is computed once per (scene, k): 6 times in total.
  - No GPU.
- **Limitation:** the same mask applies in every condition, so it cannot track pose error. It acts like a fixed reweighting of the shared baseline, Clean included.

#### (b) After Robust's pose graph: "TR-b", multi-view consistency with Y, static
- **Signal.** For frame i and each accepted neighbour j (gaps 1/3/10 from `acc`, solve.py L69):
  - back-project i's registered depth (stride 2) with K;
  - transform it with Y_j⁻¹Y_i and project it into j;
  - find the projective correspondence in j's depth, as E0 does;
  - call the pixel consistent if the point-to-plane distance is ≤ τ_d. τ_d = 5 cm, the RANSAC inlier threshold, is a natural choice that needs no tuning.
  - Optionally add an exposure-invariant colour test, such as 7×7 NCC or gradient orientation. This is needed because of fr1 auto exposure.
  - Votes from occluded or out-of-view points are ignored.
  - trust_i(p) = share of agreeing votes; a hard variant uses "≥ 50 % agree". Pixels without votes or valid depth keep trust 1.
- **Sparse alternative with almost no new code:** per-match residuals ‖Y_j⁻¹Y_i p_i − p_j‖ of the sampled matches after the pose graph, splatted like TR-a.
- **Where:**
  - (b1) In `solve.py` after `PG.solve` (L71), inside the P-solve sandbox, which binds the pool. Writes `trust_Y.npz`; `build_ypkg` copies it; `Y_PKG_EXTRA` gains one entry.
  - (b2) Or at P-map datamanager init, from the dataparser cameras (= Y in a robust package) and the pool depth. No package change; needs `--depth-unit-scale-factor 0.0002`.
- **Training:** `robust` flags plus `trust_mode`. The cameras are frozen, so only the Gaussians and the exposure gains are gated and there is no pose interaction.
- **Composition:** trust = TR-a ∧ TR-b.
- **Per-frame variant (b3):** per-frame weights from `edge_residuals_final`, which are already on disk: e.g. w_i ∝ exp(−r̄_i/0.3), normalised to mean 1. Apply them like `blur_weight`. Zero extra cost, but nearly uniform (r̄ p90 ≈ 0.4).
- **Cost:**
  - Accepted edges per (scene, k): fr1 561, fr3 about 423. That is about 1.1k / 0.85k directed warps of about 77k points each at half resolution, roughly 85M / 65M point projections.
  - Estimated tens of seconds in NumPy, a few seconds in torch on GPU.
  - Y differs per condition, so it is computed once per cell and seed (24 for the core plan).
  - Code: about 120 lines (a GT-free port of E0's association) plus the plumbing.

#### (c) Jointly during training (NF): "TR-c", re-estimated masks
- **Signal:**
  - Per-pixel residual e = mean over channels of |gt − pred| (detached), at the current resolution.
  - Box filter 9×9 to form regions.
  - Per-frame normalisation e/median(e).
  - Weight: trimmed w = 1[e_norm ≤ κ], or Cauchy w = 1/(1+(e_norm/κ)²).
  - An EMA buffer per training image of size [N, H/4, W/4] in fp16, about 8 MB for fr1, updated on each visit. A frame is revisited about every 215 steps on fr1.
  - Active from step 6000, when training reaches full resolution, until 30000.
- **Geometric alternative:** recompute TR-b with the *current* refined cameras at the export points (3000, 9000, …). This costs a few seconds per update. Early masks are meaningless because the cameras are still ≈ X.
- **Gating variants:**
  - (c1) Stock path, `batch["mask"]`: gates Gaussians, pose and exposure. Code ≈ 30 lines; no extra cost.
  - (c2) Gaussians only:
    1. Compute L_full (unmasked) and L_trust (masked).
    2. `g = torch.autograd.grad(L_full, [pose_trans, pose_rot], retain_graph=True)`.
    3. Register one-shot hooks on `pose_trans` / `pose_rot` that return g during the trainer's single backward of L_trust (hook pattern of `lock.py`), and handle the pose regulariser so it is counted once.
    4. Let the masked backward run last, so densification sees trusted pixels.
    5. Decide whether exposure gains follow the pose (all pixels) or the Gaussians (trusted pixels).

    Code ≈ 60 lines. Cost: one extra rasteriser/projection backward per step from step 6000; estimated +20–60 % training wall (+100–300 s per NF run), to be measured in a 2000-step smoke.
- **Optional extra signal:** the residual between rendered depth and sensor depth. Needs `output_depth_during_training`, which has a small cost.
- **N1:** everything runs inside P-map, with no new binds and no new files.

#### Summary table (inference)

| Option | Valid signals | Where computed (N1 role) | Files / code touched | Extra CPU | Extra GPU per run | Main limitation |
|---|---|---|---|---|---|---|
| (a) TR-a | saturation, blur, 3D-RANSAC outliers (pose-free) | P-solve (match-based) or P-map (pixel cues) | `trust_v3.py`, `solve.py` (+save inliers), allow-list, data/model flags | ≤ 1 min per (scene, k), 6× | ≈ 0 | same in every condition; blind to pose error |
| (b) TR-b | depth (± colour) consistency under Y | P-solve after `PG.solve`, or P-map init | `solve.py` or `data.py`, `Y_PKG_EXTRA`, flags | ≈ 0.5–1 min per cell | ≈ 0 (frozen cameras) | Y is self-consistent with its depth edges; colour test removes edges |
| (b3) | per-frame edge residuals | none (already on disk) | `data.py` / `model.py` weight | 0 | 0 | weights nearly uniform |
| (c1) TR-c | training residuals (± current-pose geometry) | P-map | `model.py` | 0 | ≈ 0 | removes pose signal at edges |
| (c2) TR-c G-only | as c1 | P-map | `model.py` + pose hooks | 0 | +20–60 % (estimate) | does not touch NF's rigid offset |

#### Which timing (inference)
- **Pose-dependent consistency computed before correction is invalid.** At the L5 levels, X shifts image content by roughly 40–70 px through rotation alone (7.34° × fx 547 ≈ 70 px on fr1; 4.44° × 535 ≈ 41 px on fr3), and translations of 7–13 cm add about 25–35 px at 1.5–2 m. Even Mixed gives about 19 px. Before correction, only pose-free cues (option a) make sense.
- **After correction is the natural time for geometric trust**, and composing a∧b keeps both kinds of evidence.
- **A joint mask only makes sense when poses change during mapping**, i.e. NF or robust_nf. Even then the camera optimiser should see every pixel.

### Gaps
- None of the mask-computation times has been measured. The numbers above are estimates from edge counts and image sizes.
- There is no data on the fraction or spatial pattern of pixels each variant would flag. That must come from a CPU-only pre-study before any GPU run.

## 5. An evaluation plan that fits the round-3 frozen protocol

### Takeaway
A trust-region round can use the round-3 protocol unchanged:
- the same packages and seeds k3–k5;
- branch U with neutral exposure;
- val-only decisions with the S3 rule (all 6 paired differences share a sign, and each scene median reaches 0.3 dB / 0.3 cm);
- the "保持" side-effect rule on Clean;
- test scored once.

A focused design needs 96 new trainings, plus 6 gate runs and 2 equivalence runs, at about 15–17 GPU h. A lean design that tests only (b) needs 48 + 6 runs at about 8 GPU h. Both assume the round-3 baselines can be reused from the host.

### Cited Findings
- **Protocol** — [V3 DECISIONS.md:54-55, 66, 81-87, 97](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
  - E7: PSNR and SSIM decide; LPIPS is reported only.
  - E8: neutral exposure.
  - N10: a 6-run gate on data flow only, with no condition on scores.
  - S1: unaligned centre RMSE and rotation error.
  - S2: common-support depth MAE and coverage.
  - S3: rule "成立" (all paired differences in both scenes share a strict sign, each scene median ≥ 0.3 dB / 0.3 cm); "保持" = per-scene median PSNR drop ≤ 0.2 dB, common-support depth MAE increase ≤ 5 mm, coverage drop ≤ 1 pp.
  - S4: test once after everything is locked.
  - S5: query hashes. S6: cost record. S7: budget and a 32 GPU-h ceiling.
  - D10: no evaluation during training.
- **Scorer** (`score_v3`) — [B3 robust3dgs/v3/score_v3.py:1-34](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/score_v3.py>)
  - U = G → scene frame through T_cell and s_cell.
  - Per view: PSNR, SSIM and LPIPS on the **full image**.
  - Depth on own support (reference > 0, prediction finite, accumulation ≥ 0.5), plus coverage.
  - `pair` mode: common-support MAE between two runs.
  - Trajectory: unaligned centre RMSE and RPE.
- **Noise floor:** same-cell reruns differ by up to 0.263 dB and 0.320 cm — [V3 docs/results.md:533-535, 758-760](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **GPU units from round 3** — [V3 docs/results.md:647-660](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
  - s06: 84 trainings plus val scoring = 11.44 h, i.e. **0.136 h per training** (computed here).
  - s09 (test once): 280 scoring jobs = 1.06 h.
  - s07b (O12 T/R scoring of 72 models): 0.29 h.
  - Whole round: 20.58 h.
- **O12 practice:** GT-free T/R re-anchoring is applied to the NF models and scored as report-only. NF∘R − NF = +0.93 to +3.09 dB — [V3 docs/results.md:362-389](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Reference PSNR on Clean (val, medians):** Frozen 20.70 / 21.65 dB (fr1/fr3), Robust 17.55 / 19.10, NF 16.08 / 17.18 — [V3 docs/results.md:217-231](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

### Inferences
#### Method variants (proposed keys)
- `robust_trb`: Robust plus the static TR-b mask, optionally ∧ TR-a.
- `robust_rnd`: random-mask control for `robust_trb`.
  - A random block mask (32×32 px blocks) whose kept fraction matches `robust_trb` frame by frame.
  - Seeded `SeedSequence([<new entropy>, scene_id, k, i])` and static, so it controls for "fewer pixels" and for spatial clumping.
- `robust_fw`: the same mean weight per frame as `robust_trb`, applied as a constant per-frame weight. This tests whether pixel location matters at all.
- `nf_trc_g`: NF plus TR-c, gating the Gaussians only (c2).
- `nf_trc_gp`: NF plus TR-c through the stock path, gating Gaussians and pose (c1).
- Optional `frozen_trb`: Frozen plus a consistency mask computed with X. On Clean, X are the exact poses, so this run measures what non-pose causes the mask catches; it is also a clean side-effect probe.
- **Equivalence runs:** `robust_ones` and `nf_ones` (an all-ones mask through the new code) on Mixed k3, fr1 and fr3. Each must fall within the rerun spread (0.263 dB / 0.320 cm) of the round-3 run of the same cell. This is a gate, not a result.

#### Comparisons (val, S3 per metric)
1. **Primary for (b):** `robust_trb − robust` on PSNR. The trajectory is identical by construction (frozen Y), so only image and depth metrics matter. Report common-support depth MAE and coverage.
2. **Specificity:** `robust_trb − robust_rnd` and `robust_trb − robust_fw`.
3. **Primary for (c):** `nf_trc_g − nf`.
   - Gating effect: `nf_trc_g − nf_trc_gp`.
   - Also after T/R re-anchoring, report-only as in O12: (nf_trc_g)∘R − nf∘R. This separates map-quality effects from changes of the rigid offset.
4. **Side effects on Clean (保持):** each variant against its base.
5. **Report-only:** `robust_trb − frozen` on Clean, i.e. does a mask close Robust's −3.1 / −2.6 dB gap?
6. **Pre-registration:** freeze thresholds (τ_d, κ, kernel σ, block size, start step), kept-fraction bounds for the gate, the list of comparisons and the rule before any run, as K13 did — [V3 DECISIONS.md:45](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)

#### Optional pre-GPU diagnostic (CPU, P-score side, frozen rule)
- Validate each GT-free mask against a GT-side "true inconsistency" map, i.e. consistency recomputed with G instead of Y. This mirrors how the R9 edge diagnostics fed the G2 gate.
- Report the precision and recall of "distrust".
- Start GPU work only if a pre-registered criterion holds. The GT-side map must never feed back into thresholds.

#### Counts and GPU hours (0.136 h per training incl. val scoring)

| Block | Runs | GPU h |
|---|---|---|
| Gate: Mixed k3 × fr1/fr3 × {robust_trb, robust_rnd, nf_trc_g} | 6 | 0.8 |
| Equivalence runs | 2 | 0.3 |
| Core: robust_trb, robust_rnd, nf_trc_g, nf_trc_gp × 4 conditions × 2 scenes × k3–k5 | 96 | 13.1 |
| c2 overhead on 24–30 NF runs | — | +0.6–2.0 |
| (+ `robust_fw` block) | +24 | +3.3 |
| (+ `frozen_trb` block) | +24 | +3.3 |
| (+ drift Scale L4 / Yaw L4, report-only, per variant) | +12 | +1.6 |
| O12-style T/R scoring of the NF variants (48 models) | — | ≈ 0.2 |
| Test once (≈ 150–250 scoring jobs) | — | ≈ 0.6–1.0 |

- **Total for the 4-variant core:** ≈ 15–17 GPU h, a full round on one RTX 4060 Ti and within round 3's 32 h ceiling.
- **Lean (b)-only design:** gate 0.8 h + 48 runs (`robust_trb`, `robust_rnd`) 6.5 h + test ≈ 0.4 h ≈ 7.7 GPU h.
- **CPU:**
  - TR-b: about 1 min per cell × 24.
  - TR-a: about 1 min per (scene, k) × 6.
  - Random masks: seconds.
- **Baselines:** Frozen, NF and Robust k3–k5 (72 runs) are reused from round 3 if the host still has their checkpoints and depth npz (same packages, seeds and scorer, so pairs line up by query hash S5). Otherwise retraining them costs another ≈ 9.8 GPU h.

### Gaps
- Whether three seeds per cell can resolve the expected effect is unknown. Earlier reweightings moved PSNR by ≤ 0.15 dB, which is near the 0.263 dB rerun spread.
- I did not verify that the round-3 baselines can be re-paired: the scorer version and host artifacts would need checking.

## 6. Risks visible in the project's own data: the rigid offset (O12), Robust's per-frame errors, and Frozen's exact poses on Clean

### Takeaway
The project's own numbers say the dominant error modes are ones a per-pixel trust region cannot fix:
- **NF:** its maps carry a rigid offset. About half of NF's centre error is rigid, and GT-free re-anchoring recovers +0.9 to +3.1 dB.
- **Robust:** its error is non-rigid and per frame. Aligned ATE ≈ unaligned RMSE, and RPE1 is 1.4–1.9 cm. Yet that error is almost invisible to GT-free consistency, because the post-solve residuals are small.
- **Frozen on Clean:** the poses are exact, so any mask there can only remove information.

### Cited Findings
- **O12.** NF∘R − NF, PSNR (fr1 / fr3), with centre RMSE improving by 0.66–1.27 cm — [V3 docs/results.md:383-386](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

  | Condition | fr1 (dB) | fr3 (dB) |
  |---|---|---|
  | Clean | +2.422 | +2.488 |
  | Rotation L5 | +1.115 | +0.930 |
  | Translation L5 | +3.085 | +1.357 |
  | Mixed | +2.983 | +2.609 |

- **Computed here:** unaligned centre RMSE vs aligned ATE (cm, k3–k5) from the `trajectory` block of each run's `eval_v3/val_record.json` (scorer-side, uses GT) — [V3 outputs/fr1/runs/fr1_clean_k3_nf/eval_v3/val_record.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/runs/fr1_clean_k3_nf/eval_v3/val_record.json>) and siblings

  | Method | Scene / condition | Unaligned RMSE (cm) | Aligned ATE (cm) | RPE1 translation (cm) |
  |---|---|---|---|---|
  | NF | fr1 Clean | 1.97–2.07 | 1.12–1.13 | 0.98–0.99 |
  | NF | fr3 Clean | 2.24–2.39 | 1.63–1.72 | 0.62 |
  | NF | fr1 Mixed | 2.47–2.84 | 1.27–1.42 | — |
  | NF | fr3 Mixed | 3.39–3.62 | 2.34–2.91 | — |
  | Robust | fr1 Clean | 2.39–2.44 | 2.31–2.34 | 1.92–1.94 |
  | Robust | fr3 Clean | 1.81–1.85 | 1.81–1.85 | 1.42–1.46 |
  | Robust | fr1 Mixed | 2.40–2.46 | 2.32–2.35 | — |
  | Robust | fr3 Mixed | 1.83–1.95 | 1.81–1.92 | — |

  - Robust's mean rotation error: 1.16–1.27° (fr1), 0.68–0.72° (fr3).
  - For fr1 Clean k3, Robust's RPE1 rotation is 0.93° — [V3 outputs/fr1/traj/fr1_clean_k3_robust/eval_v3/traj_metrics.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/traj/fr1_clean_k3_robust/eval_v3/traj_metrics.json>)
- **Robust is condition-independent.** Its trajectory is nearly the same in every condition (2.41–2.48 cm fr1, 1.83–2.59 cm fr3), and its edges are condition-independent — [V3 docs/results.md:309-311, 324-326](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
  - Its GT-side median edge error is 1.6 cm, while its GT-free post-solve residuals have a median of about 0.19 normalised units and only 0.2–1.1 % of edges above Huber δ (§2, computed here).
- **Frozen on Clean** has centre RMSE 0.00 and the best Clean PSNR: 20.70 / 21.65 dB vs Robust 17.55 / 19.10. Robust − Frozen on Clean: −3.142 / −2.588 dB — [V3 docs/results.md:217-231, 252](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Gaussian growth under inconsistency.** Frozen on Rotation L5, whose cameras keep the rotation error, grows the most Gaussians: up to 477,901, against medians of about 0.19–0.23 M — [V3 docs/results.md:665-680](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)
- **Full-image scoring and coverage.** Scores use the full image. Depth support needs accumulation ≥ 0.5 — [B3 robust3dgs/v3/score_v3.py:17-21](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/score_v3.py>). The seed cloud is built only from valid depth 0.1–5 m — [V3 DECISIONS.md:64](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>)
- **TUM specifics** — [PILOT HANDOFF.md:111, 114, 233](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)
  - fr1 auto exposure: gain SD 0.30 EV.
  - Val photos carry about 16 ms of real motion blur.
  - E0: depth-consistent poses rendered about 2.6 dB below clean.
- **Noise floor:** reruns differ by up to 0.263 dB / 0.320 cm, against 0.3 thresholds — [V3 docs/results.md:758-760](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

### Inferences
- **NF and the rigid offset (O12).**
  - No per-pixel mask can change the gauge.
  - In c1, residual masks early in training are dominated by misregistration at edges. Gating the pose with them removes exactly the constraint-rich pixels and could worsen the offset or slow convergence. c2 avoids this.
  - Any gain or loss of an NF+mask variant must be re-read after T/R re-anchoring. Otherwise a mask could look good or bad only because it shifted the offset.
- **Robust's per-frame errors.**
  - The error is non-rigid: aligned ≈ unaligned. Each frame is misplaced relative to the truth by about 2 cm / 0.7–1.2°, and the misplacement is the same in every condition.
  - A depth-consistency mask under Y measures the same geometry Y was solved from, so it should keep nearly all pixels apart from occlusion boundaries.
  - A colour-consistency mask would see misregistrations of roughly 9 px (0.93° × 547 px) plus parallax between neighbours, and would mostly remove textured edges. That risks a blurrier, less detailed map.
  - The Clean gap to Frozen (−3.1 / −2.6 dB) comes from rendering a Y-frame map at GT test poses. A mask can only reduce ghosting and inconsistent-supervision Gaussians; it cannot move the map, so it cannot close that gap.
  - A per-frame weight (b3) or per-frame pose refinement is the matching granularity. But pose refinement on Y (Robust+NF) was already unstable, and worse on fr3.
- **Frozen on Clean with exact poses.**
  - A mask can only remove information, apart from real blur, auto exposure and occlusion inconsistencies, so the 保持 rule will bind.
  - `frozen_trb` on Clean is the cleanest measurement of how many pixels non-pose causes flag. A large flagged fraction there would show that the mask is mostly sensor-driven.
- **Coverage.** Masks that remove the same region in every view (invalid depth, saturated windows, textureless walls if "trust needs evidence") leave that region untrained. At test it shows seed points or the background, losing PSNR and coverage. Masks must default to "trusted" where evidence is missing.
- **Effect size.** Previous reweightings were ≤ 0.15 dB and reruns differ by up to 0.263 dB. A trust-mask effect may end up "within noise" (方向一致、幅度在噪声内) even if it is real.
- **A possible upside.** In perturbed conditions with no or partial correction (Frozen, Robust), inconsistent supervision inflates the Gaussian count (up to 478k on Frozen Rotation L5) and causes ghosting. A consistency mask could reduce both. A mechanistic secondary metric should track this: Gaussian count, and PSNR at val views far from and close to training frames.

### Gaps
- The local data do not split Robust's Clean deficit into "map blur from inconsistent training frames", which a mask can address, and "misregistration of a map built in Y's frame", which it cannot. A cheap probe would render the existing round-3 Robust models at their training cameras Y. This is GT-free, sandboxed like P-est, and takes about 1 min of GPU per model. The resulting per-pixel training residuals and Gaussian counts could then be compared with Frozen-Clean. It has not been done.
- I did not test whether sigmoid(logit(0.1)) < 0.1 in float32 on the GPU, which decides whether untouched seed Gaussians are pruned.
