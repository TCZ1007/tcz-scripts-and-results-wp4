# WP2 decisions log

Every decision taken during the overnight orchestration (by the orchestrator or a step session), with the
options that were not taken and why. Format: ID · date · who · step · decision · alternatives · reason ·
made before/after seeing which data.

## O1 · 2026-12-01 · user · start · Gates signed off by the orchestrator
- Chosen: orchestrator signs off the plan and the first GPU run, logging decisions here.
- Alternatives: stop at both gates and wait for the user (nothing would run overnight).
- Reason: user chose it so experiments run overnight.

## O2 · 2026-12-01 · user · start · Env `nerfstudio_wp2` = clone of `nerfstudio`
- Chosen: clone the plugin-free `nerfstudio` env (the env WP1 B0 ran in).
- Alternatives: (a) clone `nerfstudio_wp1` and uninstall the depth plugin in the clone; (b) uninstall the plugin from `nerfstudio_wp1` (not allowed: modifies another sub-experiment's env).
- Reason: identical software state to B0 without uninstall steps; `nerfstudio_wp1`'s preflight refuses B0-type runs while its plugin is installed.

## O3 · 2026-12-01 · user · start · Scope tonight = s00–s10
- Chosen: through results, figures and audit.
- Alternatives: stop after the experiments (s07).
- Deferred to the user: delivery docs, site, commit.

## O4 · 2026-12-01 · orchestrator · plan outline · Normalization must not depend on the perturbed poses
- Chosen (principle, implementation decided in s02/s03): the world→nerfstudio transform (orientation, centre, scale) is the one computed from the clean WP1 poses for every condition; an E0 run (zero perturbation, same mechanism) must match B0 within the rerun noise.
- Alternatives: (a) keep nerfstudio's default auto-orient/centre/scale per condition and report the drift in scale as a side effect (confounds pose error with a change of scene normalization); (b) perturb only after normalization inside a plugin (more code in the training path).
- Reason: request §3 asks to remove normalization/scale as an extra variable; WP1 plan §7 flagged this.
- Made before any WP2 data.

## S00-1 · 2026-12-01 · s00 session · s00 · Sync script pulls data/ by file type at any depth
- Chosen: `data/**` → `*.json *.txt *.csv *.yml *.yaml`, skipping `images/ images_*/ depth/ depths/ rgb/` (plus the 50M per-file cap); inventory lists `data/` up to depth 2.
- Alternatives: (a) copy WP1's fixed list (`data/tum/DATA_MANIFEST.json`, `groundtruth.txt`, …) — WP2's data layout does not exist yet and would likely miss perturbed `transforms.json`/noise files; (b) pull nothing from `data/` until s03 — loses the perturbation records from the mirror if nobody updates the script.
- Reason: perturbed poses/noise draws are small text/JSON and must be mirrored; layout is decided in s02/s03, which may narrow the filter (record the change).
- Made before any WP2 data.

## S01-1 · 2026-12-01 · s01 session · s01 · Recommended way to fix the normalization (recommendation only; s02 decides, s03 implements)
- Recommended: option A — write every WP2 pose as `T_B0 · c2w` (T_B0 = the 3×4 in WP1 B0 `dataparser_transforms.json`, computed in float32 torch like nerfstudio), transform the PLY points by `T_B0` too, add `"applied_transform": T_B0` to transforms.json, train with `--orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.3719864320820986`. Jitter is added before `T_B0`, in the original world frame (metres).
- Alternatives: (B) bake the scale in as well and use `--scale-factor 1.0` (dataparser_scale becomes 1, so the depth-to-metres conversion in `30_render_test.py`/`40_depth_metrics.py` would be off by 1/0.372 without code changes); (C) plugin dataparser subclass that injects T and scale (code in the training path, needs an entry point in the env, conflicts with O2's plugin-free env; O4 alternative b); (D) nerfstudio defaults per condition (violates O4: T and scale are computed from all 249 frames incl. the test frames, so they drift with the jitter).
- Reason: A keeps `dataparser_transforms.json` = (T_B0, 0.3719864…) as in B0, so the WP1 eval chain's scale handling and splatfacto's absolute scene-unit thresholds stay unchanged, and the pose/point path through the dataparser is identity × same scale (bit-identical or ≤1e-6 to B0, to be checked by an E0 dataparser check in s03). Cost: four dataparser options differ from B0's config.yml (C06 expectations must change; record it).
- Made before any WP2 data (from source reading only).

## O5 · 2026-12-01 · orchestrator · after s00 · Main-figure reference = user's example.jpg
- User supplied the missing example figure (`../example.jpg`, copied to `ref/example_main_figure.jpg`): SVO slide, line plot "metric vs perturbation magnitude", several curves, shaded tolerance region, sample images beside it.
- Chosen: s09 follows its layout — one panel per family (rotation in degrees, translation in cm; units differ so no shared x-axis), mean ± spread over draws, shaded tolerance band only if a frozen definition (set in s02) supports it, plus an RGB / depth-error grid at fixed test views.
- Alternatives: (a) a single plot with a normalized x-axis (e.g. reprojection-error-equivalent pixels) for both families — tempting for comparison but adds a derived unit; may be added as a secondary panel if s02 defines it; (b) ignore the shaded band.
- Made before any WP2 data.

## S02-1 · 2026-12-01 · s02 session · s02 · Normalization = option A (S01-1) adopted
- Chosen: option A as recommended in S01-1 (plan §3): poses and PLY pre-multiplied by `T_B0` (float32), `applied_transform` recorded, `--orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.3719864320820986`; E0 dataparser check (plan §3.3) with element tolerance 1e-6 scene units and scale `==`, plus 3 negative controls.
- Alternatives: B (bake the scale too; eval depth would be off by 1/0.372), C (plugin dataparser; violates O2), D (defaults; violates O4).
- Reason: as S01-1; keeps the WP1 eval chain and splatfacto's scene-unit thresholds unchanged.
- Made before any WP2 data.

## S02-2 · 2026-12-01 · s02 session · s02 · Noise distribution, frames and seeds
- Chosen (plan §2): per-frame i.i.d. isotropic Gaussian `z ~ N(0, I3)`, scaled to per-axis σ = ℓ/√3 so the x-axis value ℓ = nominal RMS magnitude (deg / cm). Rotation: axis-angle `r`, right-multiplied in the OpenCV camera frame (`R' = R·Exp(r)`, centre fixed). Translation: added to the camera centre in the TUM world frame (metres, orientation fixed). No de-meaning of the 217 samples (sample mean recorded). Common random numbers: `seed = 20261201 + 100000·f + draw` (f = 1 rot, 2 trn), the same z for all levels of a (family, draw), only scaled by ℓ.
- Alternatives: (a) fixed magnitude θ with uniform random axis (every frame exactly θ off; x-axis exact, but less like sensor noise and the magnitude has no spread); (b) σ per axis as the x-axis (less intuitive; RMS = √3σ would need a conversion everywhere); (c) world-frame left-multiplication / OpenGL axes for rotation (same distribution for an isotropic law, only the z→noise mapping changes); (d) an independent seed per (family, level, draw) (levels within one draw would differ in direction pattern as well as size, making the coarse single-draw curve noisier); (e) subtract the sample mean (exactly zero-mean sample, but changes the distribution and needs a rule for rotations in different camera frames).
- Reason: Gaussian = the usual zero-mean model of pose noise; RMS magnitude is directly comparable to the frame-to-frame motion; CRN makes the coarse single-draw curve vary only in scale, while draws 1–2 give independent repeats. The noise is still a fixed function of (family, level, draw) as the brief requires.
- Made before any WP2 data.

## S02-3 · 2026-12-01 · s02 session · s02 · Coarse levels and extension rule
- Chosen (plan §5.1): rot {0.125, 0.25, 0.5, 1, 2, 4}°, trn {0.5, 1, 2, 4, 8, 16} cm, one draw each; at most one extension per family (8° / 32 cm) if the top level's ΔPSNR ≤ 3 dB.
- Alternatives: (a) 7 levels per family (e.g. down to 0.0625° / 0.25 cm): +2 runs, the low end is expected to be at the E0 level; (b) linear spacing (wastes runs in the plateau or the saturated end); (c) ranges from literature only (no TUM-specific scale).
- Reason: factor-2 spacing over 6 octaves from ~1–2 px displacement to errors of the size of the 3 Hz frame-to-frame motion (median 9.0 cm / 3.6°, from WP1 `transforms.json`) and of the WP1 D04 5° negative control; fits the 9 h budget.
- Made before any WP2 data (frame statistics are from WP1 files only).

## S02-4 · 2026-12-01 · s02 session · s02 · E0 vs B0 tolerance
- Chosen (plan §4): |E0−B0| ≤ 0.15 dB PSNR, ≤ 0.003 SSIM, ≤ 0.003 LPIPS-VGG, ≤ 0.010 m depth L1, ≤ 0.005 valid-pixel fraction; all must hold; otherwise stop before the scan.
- Alternatives: (a) 1× the WP1 rerun difference (0.041 dB; a single sample, a same-seed rerun alone could exceed it); (b) 1 dB (would let a small normalization error through); (c) run E0 twice and use their spread (+1 run, still n = 2).
- Reason: PSNR and depth L1 tolerances ≈ 3.6–3.7× the only measured rerun differences (WP1 −0.041 dB / −0.0028 m; truck −0.037 dB); SSIM/LPIPS 0.003 ≈ 7.5× the 0.0004 rerun difference (rounding floor at the third decimal); valid fraction 0.005 (rerun difference 0). All well below the 0.5 / 1 / 3 dB thresholds used later. (Rationale wording corrected after Codex plan review P2, values unchanged.)
- Made before any WP2 data.

## S02-5 · 2026-12-01 · s02 session · s02 · Dense-level rule and repeats
- Chosen (plan §5.2): L_lo = largest coarse level with it and all smaller levels ΔPSNR < 0.5 dB (virtual L1/4 if none); L_hi = smallest coarse level with ΔPSNR > 3 dB (top level if none); 3 log-spaced levels between them (candidates in fixed order k/4 for k = 1, 2, 3, 0.5, 3.5; a candidate within 5% of any run coarse level or accepted dense level is skipped; stop at 3); dense levels × draws 0–2, L_lo (if it exists) and L_hi + draws 1–2; if every coarse level is < 0.5 dB, no dense levels and only the top level gets draws 1–2. (Collision and special-case wording made fully deterministic after Codex plan review P3, before any WP2 data.)
- Alternatives: (a) fixed dense levels chosen now (runs wasted on plateaus); (b) densify around the steepest single-draw segment (slopes are noisy with one draw); (c) 5 draws at fewer levels (budget).
- Reason: deterministic, uses only quantities far above the E0 tolerance, covers the transition region; 3 draws give mean and min–max within the 9 h budget.
- Made before any WP2 data.

## S02-6 · 2026-12-01 · s02 session · s02 · Tolerated level, shaded band, "abrupt drop"
- Chosen (plan §7.2): ℓ_tol = largest tested level with it and all smaller levels at mean ΔPSNR ≤ 1.0 dB (interpolated 1-dB crossing reported as secondary); shaded band [0, ℓ_tol] only if ℓ_tol exists; "abrupt interval" only if the steepest segment of the mean curve is ≥ 2 dB/octave and ≥ 2× the median of the other slopes, else "smooth decline" if the mean curve is monotone, otherwise "no qualifying abrupt interval; non-monotone" (ties → lowest segment; interpolated crossing only between ℓ_tol and the next tested level; wording fixed after Codex plan review P3, before any WP2 data).
- Alternatives: (a) relative threshold (5% PSNR); (b) SSIM-based threshold; (c) no definition and no band (O5 b); (d) change-point fitting (needs more levels/draws than budgeted).
- Reason: simple, frozen, stated in dB like every other gate; avoids forcing a break point (REQUIREMENTS §5).
- Made before any WP2 data.

## S02-7 · 2026-12-01 · s02 session · s02 · Perturbed-point-cloud check (INIT)
- Chosen (plan §8): per family, draw 0 at ℓ_tol and at L_hi (fallbacks defined), PLY built with WP1 `tum_lib.build_init_points` from the same perturbed `c2w_cv` as training, × T_B0; zero-perturbation build must equal the WP1 PLY bitwise.
- Alternatives: (a) all coarse levels (12 runs, over budget); (b) one condition per family (less coverage of where the init could matter); (c) random init (changes a second variable).
- Reason: one "still fine" and one "clearly degraded" condition per family is the smallest set that can show whether the clean init masks or hides degradation.
- Made before any WP2 data.

## S02-8 · 2026-12-01 · s02 session · s02 · Fixed test views for the artifact grid
- Chosen (plan §9): V-mid = test index 7 `rgb/1341848000.426772.png` (B0 PSNR closest to the B0 per-view median 23.584 dB), V-near = index 12 `rgb/1341848014.234751.png` (smallest median GT depth 0.831 m), V-far = index 1 `rgb/1341847983.570684.png` (largest 2.432 m); depth-error colour scale fixed 0–0.5 m.
- Alternatives: (a) hand-picked visually interesting views (not reproducible, selection bias); (b) worst / best B0 views (mix baseline difficulty into the artifact story); (c) choose after seeing WP2 renders (post hoc).
- Reason: rule-based from WP1 B0 data only; near/far contrast separates parallax (translation) from viewing-direction (rotation) effects.
- Made before any WP2 data.

## S02-9 · 2026-12-01 · s02 session · s02 · Run stages, budget and cut order
- Chosen (plan §6): E0 runs all WP1 stages incl. C17; other runs drop the identity/small alignment-interface stages (≈10.5 min/run); cap 45 runs ≈ 7.9 h (8.7 h at 11.6 min/run); after s05 re-estimate, and if > 9 h cut in order: L_lo extra draws → L_hi extra draws → INIT to one condition per family → remaining INIT → draw 2 of dense levels; still > 9 h → stop and report; > 18 h → stop (O1). (Steps 4–5 and the terminal stop added after Codex plan review P3, before any WP2 data.) Queue stops at the first failing run.
- Alternatives: (a) all stages on every run (+~1 min/run, no new information: the interface check is run-independent); (b) cut dense draws first (would remove the repeats the requirement asks for).
- Reason: fits the ≤ 9 h / ≤ 50 run target; the 3-draw dense levels are cut only as the last step (5) before the terminal stop, and then reported as n = 2.
- Made before any WP2 data.

## S02-10 · 2026-12-01 · s02 session · s02 · Derived pixel-displacement axis d_px
- Chosen (plan §2.4): mean reprojection displacement of each training frame's own sensor-depth points (stride 8, 0.1–5 m) between clean and perturbed pose, averaged over frames; used only as a secondary x-axis in an extra figure.
- Alternatives: (a) analytic conversion with the median depth (f·θ, f·t/Z; ignores the depth distribution and roll); (b) none (O5 a not taken).
- Reason: lets the two families share one axis without changing the main per-family panels; computed from noise + WP1 data only.
- Made before any WP2 data.

## O6 · 2026-12-01 · orchestrator · gate 1 · Plan signed off as written (EXPERIMENT_PLAN.md, frozen 01:23)
- Chosen: approve the s02 plan unchanged, including the CRN noise design (S02-2) and C15/C16 record-only on perturbed runs.
- Checked: noise definitions §2 (units, frame, seeds), normalization §3 + E0 dataparser check with negatives, E0 tolerances §4, coarse levels and extension rule §5.1, deterministic dense rule §5.2, budget ≤ 45 runs ≈ 7.9–8.7 h with ordered cuts §6, ℓ_tol / abrupt-drop definitions §7.2, INIT rule §8, fixed views §9 chosen from B0 data only, checks §10 with negatives, milestones §11, revision rule §14. Three chunked Codex reviews were done in s02 (P1 WARN fixed, P2 FAIL→PASS, P3 FAIL→WARN fixed).
- Alternatives considered and not taken: (a) independent seeds per level instead of CRN — noisier curves for the same budget, CRN keeps the noise shape fixed across levels so the curve shows magnitude only; the 3 draws still sample shape variation; (b) 8 coarse levels per family (√2 spacing) — +4 runs, would push the budget past 9 h together with the dense stage; the dense stage covers the transition; (c) add training-seed repeats — out of scope (analysis study; B0b already gives a rerun reference); (d) keep C15/C16 as gates on perturbed runs — would discard real collapses as "failures".
- Made before any WP2 data.

## S03-1 · 2026-12-01 · s03 session · s03 · E0 = family "zero" without random numbers
- Chosen: E0 is built by the same generator with family `zero`: no generator is created, `z = 0`, `vec = 0`, `seed = -1` (recorded as "none"), `c2w_cv_pert` = exact copy of the clean poses; P03 regenerates `z = 0` and P04 checks the poses bitwise.
- Alternatives: (a) draw z with a seed and scale by 0 (vec = 0·z; same result, but records a meaningless seed); (b) copy WP1 transforms.json directly (would bypass the mechanism E0 is meant to test).
- Reason: E0 must go through exactly the same code path as the perturbed runs (plan §4) without inventing a seed. Made before any WP2 training.

## S03-2 · 2026-12-01 · s03 session · s03 · Source of the clean poses
- Chosen: clean OpenCV c2w of each training frame = `tum_lib.pose_c2w` of the TUM groundtruth row whose timestamp string is recorded in WP1 `CONVERT_MANIFEST.json` (`gt_ts`) — the same computation WP1 `10_tum_to_ns.py` did. P03 cross-checks it against `gl_to_cv(WP1 transforms.json)` (≤ 1e-12; measured 0.0).
- Alternatives: (a) `gl_to_cv` of WP1 transforms.json (also exact, but then the P03 cross-check compares a value with itself).
- Reason: two independent sources; P07b (zero-perturbation point cloud bitwise = WP1 PLY) needs the exact WP1 inputs. Made before any WP2 training.

## S03-3 · 2026-12-01 · s03 session · s03 · WP1 helper scripts are copied byte-identically, not imported from wp1/
- Chosen: `tum_lib.py`, `30_render_test.py`, `40_depth_metrics.py`, `ns_runpy.py` are WP1 copies with one added line 2 (source path + sha256); the offline test checks that the rest is byte-identical to the current WP1 file. `pose_small_transform.json` is a byte copy. They read their constants from the WP2 `collect_run.py`.
- Alternatives: (a) `sys.path` import of `wp1/scripts/tum_lib.py` (plan §8 wording) — a Python import can write `__pycache__` into wp1/scripts and change the WP1 witness; (b) rewrite the helpers (risk of drift).
- Reason: identical code without any write path into WP1. Made before any WP2 training.

## S03-4 · 2026-12-01 · s03 session · s03 · One source for the ns-train command; P10 reference = B0's recorded argv
- Chosen: `collect_run.train_cmd(run)` builds the command; `20_run_ns.sh` reads it via `collect_run.py train-cmd` (no hard-coded args in the shell); P10 compares it with B0's real argv from `wp1/outputs/B0_A/_wrap/train_torch_mem.json` (allowed: value changes of `--experiment-name`, `--data`; additions of the 4 option-A options in the dataparser segment). collect post re-checks the argv ns-train actually received. WP2 allows no extra ns-train option.
- Alternatives: keep WP1's `DP_ARGS` array in the shell plus a test that the two agree.
- Reason: a single source cannot drift; the B0 argv is the only exact record of B0's command. Made before any WP2 training.

## S03-5 · 2026-12-01 · s03 session · s03 · Condition directory layout, refusal/skip, staleness
- Chosen: `data/conditions/<run>/{transforms.json, init_points.ply, noise.npz, noise_stats.json, CONDITION_MANIFEST.json, rgb→WP1 raw, depth→WP1 raw}`, files 0444, dir 0555, written to a temp dir and renamed. If the directory exists, `10_make_condition.py` runs `11_check_condition.py` on it: manifest (family, level, draw, init, no override) matches and all checks pass → "EXISTS-OK" (exit 0, not rebuilt; this is how s05 reuses `rot_1deg_d0`/`trn_4cm_d0` built in s03); otherwise exit 2 (delete by hand). P09 also requires the generator scripts' sha256 (`10_make_condition.py`, `wp2_noise.py`, `tum_lib.py`) to equal the current files, so a condition built by an older generator fails and must be rebuilt (done once in s03 after the review fixes).
- Alternatives: (a) always refuse (s05 would have to delete s03's conditions); (b) compare file sha256 (noise.npz zip timestamps are not deterministic).
- Reason: idempotent queue, no silent reuse of stale data. Made before any WP2 training.

## S03-6 · 2026-12-01 · s03 session · s03 · d_px frames without retained points
- Chosen: plan §2.4 does not define the frame mean when every point of a frame projects to depth ≤ 0.1 m; such frames are excluded from both d_px averages and counted (`n_frames_without_points`). E0 gives d_px ≈ 1.1e-13 px (floating-point round trip), not exactly 0.
- Alternatives: fail the build (would block a training run because of a secondary-axis quantity); count the frame as NaN (poisons the mean).
- Reason: Codex K1 raised it as MINOR; re-review K1 re1 accepted the rule. Current conditions have 0 such frames. Made before any WP2 training.

## S03-7 · 2026-12-01 · s03 session · s03 · Queue-level P08 guard = new 05_guard_now.sh
- Chosen: `05_guard_now.sh LABEL` with the verbatim s01 `fingerprint()` compared with `logs/env/01_guard_before_20261201_005840.txt`, an explicit exit-status pre-check of every fingerprint command, `PYTHONDONTWRITEBYTECODE=1`, `GIT_OPTIONAL_LOCKS=0`, plus the WP1 witness.
- Alternatives: call s01's `04_guard_check.sh` (it rewrites the s01 evidence file `04_guard_after_verify_<TS>.txt` and needs the verify log).
- Reason: same fingerprint, no overwrite of s01 records; review K4 hardening. Made before any WP2 training.

## S03-8 · 2026-12-01 · s03 session · s03 · Sync script narrowed/extended for the real layout (S00-1 follow-up)
- Chosen: `scripts/sync_from_tool.sh` additionally pulls `data/**/*.npz` up to 1 MB (noise.npz ≈ 90 KB, the reproduction record) and `outputs/<run>/fixed_views/*.png` (plan §9 grid); `init_points.ply`, `*.npy`, checkpoints and renders stay remote. The 50 MB per-file cap for logs / tfevents is kept as in WP1.
- Alternatives: (a) leave the S00-1 filter (noise.npz and fixed-view PNGs would be missing from the mirror); (b) lower the cap (TB event files of a 30k-step run are a few MB; WP1 used 50 MB).
- Reason: brief s03; Codex K4 rebuttal on the rsync pattern verified with a local rsync test. Made before any WP2 training.

## S03-9 · 2026-12-01 · s03 session · s03 · Not-applicable checks are listed, not set to True
- Chosen: on perturbed runs C16 (median-ratio gate), C17 and C19 are written to `plan_checks_not_applicable` with the reason; the C15 valid-fraction and C16 ratio values are recorded in `c15_c16_record`. `all_checks_pass` requires every entry of `checks` to be literally `True`.
- Alternatives: set them to True (looks like a pass that was never evaluated).
- Reason: plan §10.1 (record-only on perturbed runs) without vacuous passes. Made before any WP2 training.

## S03-10 · 2026-12-01 · s03 session · s03 · Code review outcome (Codex gpt-5.6-sol, chunked K1–K4)
- K1 WARN → re1 PASS (INIT sha256 of both builds, split validation on every build; S03-6). K2 WARN → re1 PASS (every §3.3 item records max diff/bitwise; P08 negative asserts False; `created` timestamp). K3 WARN → re1 PASS (C06 transform shape). K4 FAIL → re1 FAIL → re2 WARN: 2 of 3 MAJORs rebutted with evidence (sampler already closes lock fds 6–9; rsync pattern matches at depth), 1 fixed (no bytecode writes in guarded envs + explicit status pre-check); accepted residual: `tee` failure propagation (WP1 pattern). No open MAJOR. Files `refine-logs/code_review_K*.md`.

## O7 · 2026-12-01 · orchestrator · gate 2 · First GPU run (E0) approved
- Checked myself: offline test log `SUMMARY pass=99 fail=0 negatives=14`; E0 `check_dataparser.json` mode full ok, every max_abs_diff 0.0 (bitwise identical to B0 incl. 300000 points); E0 `check_condition.json` ok; Codex K1–K3 PASS after re-review, K4 WARN (no open MAJOR; two MAJORs rebutted with evidence that Codex accepted, one fixed); no GPU process, no WP2 outputs yet.
- Accepted s03 implementation choices: S03-3 (byte-identical copy of WP1 `tum_lib.py` instead of importing from wp1/, to avoid writing `__pycache__` into WP1 — functionally the same as plan §8 "import WP1 tum_lib", not a plan revision); S03-6 (frames without valid points excluded from d_px and counted); S03-9 (`plan_checks_not_applicable` list instead of marking C16/C17 True).
- Alternatives: (a) ask s03 to run a GPU smoke before E0 — redundant, E0 is itself the end-to-end smoke (12 min) and has the stricter acceptance (§4); (b) hold until the user wakes — loses ~8 GPU h overnight; user chose O1.

## S04-1 · 2026-12-01 · s04 session · s04 · E0 vs B0 comparison script and its negative controls
- Chosen: `wp2/scripts/80_compare_e0_b0.py` (stdlib only, read-only on WP1, refuses to write under wp1/). Gates = plan §4 (5 tolerances on |E0 − B0|) **plus** preconditions: both summaries `all_checks_pass` with empty `failed_checks`, run names E0 / B0_A, 32 test views, same iterations and dataparser scale, identical `names.txt`, same per-view keys, per-view PSNR mean == unified PSNR (1e-4) for both runs. Exit 0 only if all hold. Record-only items as plan §4. Negative controls kept in `logs/train/E0/negctl/`: `--tol-scale 0` (exit 1; fails PSNR/SSIM/LPIPS/depth L1, valid ratio diff is exactly 0 so it stays pass), tampered E0 PSNR +0.2 (exit 1), tampered depth L1 +0.016 m (exit 1), tampered `all_checks_pass=False` (exit 1); rerun determinism: `negctl/e0_vs_b0_rerun.json` identical to `e0_vs_b0.json` after dropping the `inputs` block (inputs block not compared).
- Note: a first depth control with +0.011 m did **not** fail (exit 0) because E0 is 0.0056 m below B0, so the tampered diff was +0.0054 m, inside tolerance — control design error, not a script bug; replaced by +0.016 m. Files of both kept.
- Alternatives: (a) only the 5 tolerances (would pass a summary from a failed or wrong run); (b) compare per-view too as a gate (plan §4 makes it record-only).
- Reason: brief s04 item 3; the plan's tolerance table is the gate, the preconditions only guard the inputs. Dry run on WP1 B0b vs B0 reproduced the plan's ε column (−0.041 dB, +0.0004, −0.0004, −0.0028 m, 0.0000) and failed only on the run-name precondition.

## S05-1 · 2026-12-01 · s05 session · s05 · C08 failed on rot_0p25deg_d0 from a sub-interval stage → post-script fix, collect post re-run only
- Observation: queue `queue_20261201_023356` stopped after `rot_0p25deg_d0` (run_exit 1, all stages exit 0, `collect_exit=1`). Only failed check: `C08_vram_sampled_timestamps_ok`. Cause: stage `fixed_views` lasted 0.45 s (02:54:19.02–19.48) and fell entirely between two 0.5 s nvidia-smi samples → `per_stage.fixed_views.n_samples = 0`; it was bracketed and the bracketing gap was 0.5 s (limit `MAX_SAMPLE_GAP_S` = 2.0 s); timestamps monotonic, 1154 samples, 0 unparsed rows, every other stage had samples with max gap 0.501 s. Plan C08 (inherited from WP1 §10: "vram.csv has data and timestamps monotonic") held; the per-stage `n_samples > 0` clause was an implementation addition that cannot be guaranteed for a stage shorter than the sampling interval (E0 and rot_0p125deg_d0 passed by chance, 1 sample each). Not a training-result failure; no threshold of the plan changed.
- Chosen: in `wp2/scripts/collect_run.py` `s_mem()` accept `n_samples == 0` only when the stage is shorter than `MAX_SAMPLE_GAP_S` (end − start < 2.0 s); `bracketed` and `max_gap_incl_boundaries_s <= 2.0` stay required for every stage. Diff (backup `wp2/logs/train/collect_run.py.pre_s05fix`):
  ```
  -            d.get("bracketed") and d.get("n_samples", 0) > 0
  +            d.get("bracketed")
  +            and (d.get("n_samples", 0) > 0
  +                 or ctx["st"][k]["end_epoch"] - ctx["st"][k]["start_epoch"] < MAX_SAMPLE_GAP_S)
               ...
  -            and d["max_gap_incl_boundaries_s"] <= MAX_SAMPLE_GAP_S for d in ps.values())
  +            and d["max_gap_incl_boundaries_s"] <= MAX_SAMPLE_GAP_S for k, d in ps.items())
  ```
  Then re-ran only `collect_run.py post --run rot_0p25deg_d0 ... --pipeline-exit 0` (no retraining; log `logs/train/rot_0p25deg_d0/collect_post_rerun_s05fix.log`; old `summary.json`/`run_meta.json` kept as `*.pre_s05fix.json`). Diff old → new summary: only `plan_checks.C08…`, `failed_checks`, `all_checks_pass` changed; all metric values identical. Offline tests after the patch: 99/99 PASS, 14 negatives (`logs/train/offline_tests_s05fix.log`). collect_run.py is not in P09's `GENERATOR_FILES`, so condition directories are unaffected. The remaining 10 runs were queued with `RUNLIST_s05_cont.txt` (`queue_20261201_025832`).
- Alternatives: (a) retrain rot_0p25deg_d0 (costs 10.5 GPU min and could fail again by chance, the check not the run was wrong); (b) lower the sample interval (changes the run wrapper for later runs only, still not guaranteed); (c) drop the per-stage sample requirement entirely (weaker than needed for the long stages).
- Reason: brief s05 item 3 (post-stage script bug → fix script, re-run only collect post, record).

## S05-2 · 2026-12-01 · s05 session · s05 · Extension rule §5.1 (conditional branch, not a revision): not triggered
- Inputs (`wp2/logs/train/scan_summary.json`, unified evaluation, ΔPSNR = PSNR(E0) − PSNR(run), E0 PSNR 23.3283 dB): `rot_4deg_d0` PSNR 14.7869 dB → ΔPSNR **8.541 dB**; `trn_16cm_d0` PSNR 14.7239 dB → ΔPSNR **8.604 dB**.
- Rule: largest coarse level ΔPSNR ≤ 3 dB → add 2ℓ_max. Both > 3 dB → `rot_8deg_d0` and `trn_32cm_d0` are **not** run; no `RUNLIST_s05_ext.txt` written. Coarse scan = 12 runs.
- Alternatives: none (frozen rule).

## S05-3 · 2026-12-01 · s05 session · s05 · Scan summary script 81_summarize_scan.py and its controls
- Chosen: `wp2/scripts/81_summarize_scan.py` (stdlib only, read-only on inputs, writes only `logs/train/scan_summary.{json,csv}` or `--out-prefix`). Rows = E0 + every `rot_*`/`trn_*`/`init_*` run with a `summary.json`; values copied from `summary.json`, and **exactly** cross-checked against the source files: unified PSNR/SSIM/LPIPS vs `outputs/<run>/unified/results.json`; depth L1/AbsRel/RMSE/δ<1.25/valid ratio mean+min vs `logs/train/<run>/depth_metrics.json` `aggregate`; measured RMS + d_px vs `data/conditions/<run>/noise_stats.json`; condition family/level/draw/init vs the run name. Refuses (exit 1, nothing written) on any mismatch, `all_checks_pass` ≠ true, non-empty `failed_checks`/`collector_errors`, or a missing E0. Group stats per (family, init, level): mean/min/max/n. Δ signs as plan §7.1 (ΔPSNR = E0 − run; Δdepth L1 = run − E0). `queue_wall_s` = wall of the run's latest queue entry with make_exit 0, plus `queue_run_exit` (so rot_0p25deg_d0's single entry, run_exit 1 before the S05-1 re-collect, keeps its 617 s; its `all_checks_pass` comes from the current summary).
- Negative controls (`wp2/scripts/82_negctl_summarize.sh RUN`, outputs `logs/train/scan_negctl/`): tampered copies of `trn_16cm_d0` (and earlier `rot_0p125deg_d0`) summary — PSNR +0.1, depth L1 +0.01 m, d_px ×1.01, `all_checks_pass=False`, level ×2 — each refused with exit 1 and no output file; untampered exit 0. Real failed summary `rot_0p25deg_d0/summary.pre_s05fix.json` (C08 False) also refused (`real_c08_failed.out`).
- Alternatives: (a) read only `summary.json` (would not detect a tampered or stale summary); (b) tolerance-based comparison (the summary copies the values verbatim, so exact equality is the right test).
- Reason: brief s05 item 4; reused by s06/s07/s08.

## O8 · 2026-12-01 · orchestrator · s05 review · s05 PASS; C08 post-check fix S05-1 accepted
- Checked myself: 12 coarse `summary.json` (mirror) all `all_checks_pass` true, `failed_checks` []; `scan_summary.json` PSNR / ΔPSNR / depth L1 of all 13 rows equal the per-run `summary.json` `unified_PSNR`; final queue log `queue done exit=0`, `GUARD OK (queue_end)`, `WP1 WITNESS OK 2770f2f7…ab7fdd`; remote `diff collect_run.py.pre_s05fix collect_run.py` = exactly the S05-1 diff (+ comment); `offline_tests_s05fix.log` `SUMMARY pass=99 fail=0 negatives=14`; GPU idle, no tmux session left.
- Accepted S05-1: the per-stage `n_samples > 0` clause was an implementation addition beyond plan C08 ("vram.csv has data, timestamps monotonic"); the fix only exempts stages shorter than the 2 s gap limit and keeps bracketing + max-gap for every stage. Not a plan revision, no threshold changed, no retraining, metrics of rot_0p25deg_d0 unchanged.
- Alternatives: (a) reject and retrain rot_0p25deg_d0 — the check, not the run, was wrong, and the retrain could fail again by chance; (b) treat as a plan revision and wait for the user (gate 3) — not needed, plan C08 text is unchanged; (c) also re-collect E0 and rot_0p125deg_d0 under the new clause — they already pass under the stricter old clause, so no change possible.

## O9 · 2026-12-01 · orchestrator · s06 · Dense levels by the frozen rule §5.2 (applied after seeing the coarse scan; rule frozen before any WP2 data)
- Inputs: coarse ΔPSNR (E0 − run, dB, `scan_summary.json`, draw 0): rot 0.125° 0.238, 0.25° 0.728, 0.5° 1.800, 1° 3.511, 2° 5.983, 4° 8.541; trn 0.5 cm 0.379, 1 cm 1.031, 2 cm 2.281, 4 cm 4.164, 8 cm 6.417, 16 cm 8.604. No extension levels (S05-2).
- **rot**: L_lo = 0.125° (0.238 < 0.5; 0.25° has 0.728 ≥ 0.5). L_hi = 1° (first > 3 dB: 3.511; 0.5° has 1.800). L_hi/L_lo = 8. ℓ_k = 0.125·8^(k/4): k=1 → 0.210224 → **0.210°** (nearest existing 0.25°: ratio 0.84, no conflict); k=2 → 0.353553 → **0.354°** (0.25°: 1.416, 0.5°: 0.708); k=3 → 0.594604 → **0.595°** (0.5°: 1.19, 1°: 0.595). 3 accepted, k = 0.5 / 3.5 not used.
- **trn**: L_lo = 0.5 cm (0.379 < 0.5; 1 cm has 1.031). L_hi = 4 cm (4.164; 2 cm has 2.281 ≤ 3). L_hi/L_lo = 8. ℓ_k = 0.5·8^(k/4): k=1 → 0.840896 → **0.841 cm** (1 cm: 0.841); k=2 → 1.414214 → **1.41 cm** (1 cm: 1.41, 2 cm: 0.705); k=3 → 2.378414 → **2.38 cm** (2 cm: 1.19, 4 cm: 0.595). 3 accepted.
- Special case (all coarse < 0.5 dB) does not apply to either family.
- Runs (§5.2 item 4), names from `wp2_noise.run_name` (`%.3g`): rot_0p21deg_d{0,1,2}, rot_0p354deg_d{0,1,2}, rot_0p595deg_d{0,1,2}, rot_0p125deg_d{1,2}, rot_1deg_d{1,2}; trn_0p841cm_d{0,1,2}, trn_1p41cm_d{0,1,2}, trn_2p38cm_d{0,1,2}, trn_0p5cm_d{1,2}, trn_4cm_d{1,2} = 26 runs (plan maximum).
- Budget §6: used 2.23 h (8043 s) + 26 × 607.25 s (4.39 h) + INIT 4 × 607.25 s (0.67 h) = 7.29 h ≤ 9 h → no cut applied. Conservative 11.6 min/run: 8.03 h, still ≤ 9 h.
- Run order: rot block then trn block; within a family dense draw 0 (small → large), then dense draws 1, 2, then L_lo / L_hi repeats. So if the queue stops, the earliest-completed runs give the most new information per family. Alternatives: (a) interleave families (no benefit with no cut needed); (b) repeats of key levels first (less new level information early).
- Alternatives to the rule itself: none (frozen rule; the orchestrator only applies it). Note: 0.210 is named `0p21` because `%.3g` drops the trailing zero; the value is still exactly 0.21 (run_name refuses inexact levels).

## S06-1 · 2026-12-01 · s06 session · s06 · Negative control run for 82_negctl_summarize.sh, and keeping the s05 control files
- Chosen: `trn_2p38cm_d1` (a dense, non-draw-0 run, from the middle of the trn block, so the control covers a run with a dense level name `2p38` and draw ≠ 0 that s05 could not test). Before running, copied `logs/train/scan_negctl/` to `logs/train/scan_negctl_s05_snapshot/` because `82_negctl_summarize.sh` writes fixed file names and would otherwise overwrite the s05 tampered copies/outputs; the s06 transcript is `scan_negctl/negctl_trn_2p38cm_d1.txt`. Result: 5/5 tampered copies refused (81 exit 1, no output written), untampered exit 0, wrapper exit 0.
- Not chosen: (a) a rot run (e.g. `rot_0p21deg_d0`) — equally valid; the brief asks for one run, and s05 already used a trn run only at draw 0, so the choice was made on the dense-name + draw ≠ 0 reason above; (b) letting the script overwrite the s05 files without a snapshot — loses s05 evidence; (c) editing 82 to take an output dir — a script change not needed for this step.

## S06-2 · 2026-12-01 · s06 session · s06 · Which fixed views were inspected
- Chosen: per family draw 0 of all three dense levels next to E0 and L_hi draw 0 (rot: E0, 0.21°, 0.354°, 0.595°, 1°; trn: E0, 0.841, 1.41, 2.38, 4 cm), columns V-mid / V-near / V-far render + V-mid depth_err; draws 0/1/2 of the largest dense level per family (rot 0.595°, trn 2.38 cm). Montages built on the remote in /tmp with the env's PIL (read-only on outputs, removed afterwards); not kept in the workspace.
- Not chosen: one level only per family (the brief minimum) — the full dense row costs nothing extra and shows the progression; the smallest dense level for the draw comparison — differences between draws are expected to be least visible there.

## O10 · 2026-12-01 · orchestrator · s06 review · s06 PASS
- Checked myself: remote queue `queue_20261201_091132.log` ends `queue done exit=0`, `WP1 WITNESS OK 2770f2f7…ab7fdd`; GPU idle, no tmux left. Mirror `scan_summary.json` n_runs 39, all 39 `all_checks_pass`; spot checks rot_0p354deg_d2, trn_2p38cm_d1, rot_1deg_d2: PSNR equals `summary.json` `unified_PSNR`, `failed_checks` []. No scripts changed in s06. Accepted S06-1, S06-2.
- Alternatives: none needed (all gates passed).

## O11 · 2026-12-01 · orchestrator · s07 · ℓ_tol (§7.2) and INIT conditions (§8), applied after s06 data with the frozen definitions
- Mean ΔPSNR per level (E0 − run, dB, `scan_summary.json` groups, n in brackets):
  - rot: 0.125° 0.234 (3), 0.21° 0.576 (3), 0.25° 0.728 (1), 0.354° 1.099 (3), 0.5° 1.800 (1), 0.595° 2.039 (3), 1° 3.381 (3), 2° 5.983 (1), 4° 8.541 (1).
  - trn: 0.5 cm 0.455 (3), 0.841 cm 1.013 (3), 1 cm 1.031 (1), 1.41 cm 1.742 (3), 2 cm 2.281 (1), 2.38 cm 2.855 (3), 4 cm 4.310 (3), 8 cm 6.417 (1), 16 cm 8.604 (1).
- **ℓ_tol** (largest level with it and all smaller levels mean ΔPSNR ≤ 1.0 dB): rot **0.25°** (n = 1; next 0.354° = 1.099); trn **0.5 cm** (n = 3; next 0.841 cm = 1.013). Auxiliary log-linear 1-dB crossing (labelled "interpolated"): rot 0.323°, trn 0.831 cm. Caveat for s08: rot ℓ_tol is a coarse level with n = 1, and one draw at the smaller 0.21° reached 0.841 dB. Depth auxiliary (mean Δdepth L1 ≤ 0.02 m): rot 0.25°, trn 1 cm (record only).
- **INIT §8**: (a) ℓ_tol, (b) L_hi (O9). rot (a) 0.25°, (b) 1°; trn (a) 0.5 cm, (b) 4 cm; (a) ≠ (b) in both families → 4 runs, draw 0: `init_rot_0p25deg_d0`, `init_rot_1deg_d0`, `init_trn_0p5cm_d0`, `init_trn_4cm_d0`. Paired clean-cloud references: `rot_0p25deg_d0` (n = 1), `rot_1deg_d0` (level n = 3), `trn_0p5cm_d0` (n = 3), `trn_4cm_d0` (n = 3).
- Budget §6: used 6.61 h + 4 × 604.7 s (0.67 h) = 7.28 h ≤ 9 h → no cut.
- Abrupt-drop interval (§7.2) is left to s08 (description only, not used for selection). s08's script must reproduce the ℓ_tol values above; a mismatch is an ESCALATE.
- Alternatives: none for the rules (frozen). Not chosen: use the interpolated crossing instead of ℓ_tol for INIT (the plan says ℓ_tol, a run level); use 0.21° for rot (a) because it has n = 3 (the plan rule picks the largest level that passes, not the best-sampled one).

## S07-1 · 2026-12-01 · s07 session · s07 · INIT pairing table as a separate read-only script 83_init_pairs.py
- Chosen: new `wp2/scripts/83_init_pairs.py` (numpy, CPU, read-only) → `logs/train/init_pairs.{json,csv}` + `logs/train/init_pairing_check.json`. It reads `scan_summary.json` (81 output), pairs each `init_*` row with the same name without `init_` (same family / level / unit, draw 0, init false), re-checks the used row values against both runs' `summary.json`, checks that every array of the two `noise.npz` (incl. `c2w_cv_pert`) is bitwise equal and `transforms.json` is byte-identical, that `init_points.ply` differs, that the INIT manifest has two equal build sha256 values and that P07 passed; refuses (exit 1, nothing written) otherwise. Level range = 81's clean group for that level (n, PSNR / depth L1 min–max).
- Not chosen: put the pairing into 81 (81 is stdlib-only and already reviewed/used by s05/s06; a numpy pose check would change its dependencies and its output schema mid-scan); a separate pose-only check script plus pairing in 81 (two places for one §8 requirement).

## S07-2 · 2026-12-01 · s07 session · s07 · Negative controls for 83 (84_negctl_init_pairs.sh)
- Chosen: `wp2/scripts/84_negctl_init_pairs.sh` on pair `init_rot_1deg_d0`/`rot_1deg_d0`, tampered copies in `logs/train/init_negctl/`, outputs of the controls only under `init_negctl/out_*`: (1) `c2w_cv_pert[100,0,3]` moved by 1 ulp, (2) the INIT run given draw 1's `noise.npz`, (3) pairing with draw 1, (4) pairing with another level (0.5°), (5) pairing with another INIT run (other family), (6) clean `summary.json` with PSNR + 1e-4. All six refused (exit 1, nothing written), untampered call exit 0 → `init_negctl/negctl_summary.txt` "ALL OK".
- Not chosen: a single control (the brief minimum) — pose tampering and wrong pairing are different failure modes and both are cheap; tampering the real condition files (WP2 condition dirs are read-only and used by the summaries).

## S07-3 · 2026-12-01 · s07 session · s07 · Which fixed views were inspected
- Chosen: per INIT run a 2-row montage (clean-cloud pair on top, INIT below) of V-mid / V-near / V-far render + V-mid depth_err, same columns as S06-2; built on the remote in /tmp with the env's PIL (read-only on outputs), copied to the local scratchpad for viewing, not kept in the workspace.
- Not chosen: add the d1/d2 clean draws of the level to the montage — the brief asks for a side-by-side with the paired run; draw-to-draw variation was already described in s06.

## O12 · 2026-12-01 · orchestrator · s07 review · s07 PASS; all GPU work done
- Checked myself: remote `queue_20261201_164632.log` `queue done exit=0`, WP1 witness OK; GPU idle, no tmux. Mirror `scan_summary.json` 43 runs all `all_checks_pass`; spot checks init_rot_1deg_d0 (PSNR 19.7174) and init_trn_0p5cm_d0 (22.9660) equal `summary.json`, `failed_checks` []; `init_pairs.{json,csv}` and `init_pairing_check.json` present. Accepted S07-1…S07-3 and the new read-only scripts `83_init_pairs.py`, `84_negctl_init_pairs.sh`.
- Final GPU time 7.30 h (43 runs) ≤ 9 h; no §6 cut was ever applied.
- Alternatives: none needed.

## S08-1 · 2026-12-01 · s08 session · s08 · Independent computation of the §7.2 values
- Chosen: new local `scripts/wp2_results_lib.py` (stdlib) reads every `logs/train/<run>/summary.json` directly, groups by the run name itself and applies §7.2 verbatim (ℓ_tol, log-linear 1-dB crossing, depth auxiliary, slopes / s_max / median of the other slopes / verdict). It does not read 81's `groups`; `results_check.py` R8 then requires lib = `scan_summary.json` (runs and groups), = `init_pairs.json`, = `e0_vs_b0.json`. Result equals O11 (rot 0.25° / 0.323° / 0.25°, trn 0.5 cm / 0.831 cm / 1 cm). Abrupt-drop (§7.2, first computed here): rot 1°–2° (s_max 2.601 dB/octave, median of the others 0.952, ratio 2.73); trn smooth decline (s_max 2.289 on 2 → 2.38 cm, median 1.434, ratio 1.60 < 2).
- Not chosen: reuse 81's `groups` (not independent); recompute on the remote (no need: all inputs are mirrored).

## S08-2 · 2026-12-01 · s08 session · s08 · Provenance rule of results_check.py R1 and EN/ZH rule R6
- Chosen: allowed numbers = formatted values of the fields the documents use (lib per-run fields, groups, family values; `e0_vs_b0.json` gated/record_only; `init_pairs.json`; `queue_walltimes.json`; fixed-view index/PSNR/depth L1 of the cited runs) + a 9-entry allowlist of plan constants; 3–6 decimals always, 1–2 decimals only for low-precision columns or exact values, 0 decimals for integers / low-precision |x| ≥ 10. R6: same number set in both docs and the same prose numbers with the same counts. Reason: the first version (all leaves of 43 `summary.json`, WP1 style; set comparison) did not catch two negative tests (an invented "1.234" matched `trn_1p41cm_d0` `measured_cm.median` 1.2336; a swapped ZH number also present elsewhere). Number tokens adjacent to CJK characters are now checked (ASCII-only lookbehind).
- Not chosen: WP1 rule unchanged (shown too permissive with 43 runs); per-cell provenance mapping for prose (much more code, the tables are already cell-exact via R2).

## S08-3 · 2026-12-01 · s08 session · s08 · GPU time source: new remote read-only script 85_queue_walltimes.py
- Chosen: `wp2/scripts/85_queue_walltimes.py` (stdlib, read-only on logs) → `logs/train/queue_walltimes.json` (first `queue start` and the `queue done` line of every queue log; total 26,277 s = 7.30 h). Reason: the s06 queue log is 105 MB and is not mirrored by `sync_from_tool.sh` (50 MB cap); the mirrored copy is a stale partial copy (17 MB, from a mid-run sync) without the `queue done` line.
- Not chosen: sum of per-run `queue_wall_s` (26,172 s; excludes guard time, differs from the 7.30 h the earlier steps reported); raising the sync size cap (sync script change outside this step).

## S08-4 · 2026-12-01 · s08 session · s08 · Document layout choices
- Chosen: the Chinese document uses the generated English tables verbatim (as WP1; R2 requires the same lines in both); per-view table for draw 0 of E0, the smallest level, ℓ_tol, L_hi and the largest level of each family plus the four INIT runs; visual descriptions merged from the s04–s07 reports, one item per condition group, each with view names; Figures subsection left as "added in s09". One Codex wording finding (rot vs trn "similar in degree") removed (`results_review_R1.md`).
- Not chosen: translate table headers (would need two table sets and weaken R2); per-view table for all 43 runs (in `fixed_views.json`; not needed for the descriptions).

## O13 · 2026-12-01 · orchestrator · s08 review · s08 PASS; stale s06 queue log in the mirror
- Checked myself: `python3 scripts/results_check.py` exit 0, `RESULTS_CHECK.json` all_pass true, 78 checks. I recomputed §7.2 slopes from `scan_summary.json` groups independently: rot s_max 2.601 dB/oct (1°→2°), median of the other segments 0.952, ratio 2.73 → abrupt-drop interval 1°–2°; trn s_max 2.289 (2→2.38 cm), median 1.434, ratio 1.60 → smooth decline. Both match the s08 report. ℓ_tol / interpolation / depth auxiliary match O11. Accepted S08-1…S08-4 and the removal of the cross-family visual comparison sentence (Codex review R1).
- Note for s10 / the user: the rot "abrupt" verdict is close to the boundary (the next segment 2°→4° is 2.559; 2° and 4° have n = 1). The document states this without interpretation; I keep it, because the frozen rule decides and the plan forbids re-tuning it.
- Stale mirror copy: remote `queue_20261201_091132.log` (105 MB, progress bars) exceeds the 50 MB sync limit, so the mirror held a 09:54 partial copy. Chosen: rename the local copy to `queue_20261201_091132.log.PARTIAL_synced_0954` (sync never re-pulls a > 50 MB file, so the name stays), keep the full log remote (listed in `REMOTE_INVENTORY.txt`, per root rule "big files stay remote"); run times come from the small `.tsv` (mirrored, complete) and `queue_walltimes.json`. Alternatives: (a) raise the sync limit or add an exception (breaks the root rule for one log); (b) create a stripped copy on remote (another derived file to keep in sync); (c) leave the partial copy under the original name (misleading).

## S09-1 · 2026-12-01 · s09 session · s09 · Draw on the remote, assert locally (stdlib)
- Chosen: figures drawn by the new remote script `wp2/scripts/90_figures.py` with the matplotlib 3.7.5 already in `nerfstudio_wp2` (no install); output in remote `docs/figures/` (WP1 location convention), mirrored by the existing sync (docs/ is pulled recursively). Local assertions `scripts/figure_asserts.py` are stdlib only, with an own PNG decoder `scripts/png_stdlib.py` (pixel check of the grid tiles). Reason: the local Python has no numpy / matplotlib / Pillow and the brief forbids installs.
- Not chosen: drawing locally (WP1 style; impossible without packages); asserting on the remote with numpy (the brief puts the asserts in the local `scripts/`, and the local check is independent of the remote env).

## S09-2 · 2026-12-01 · s09 session · s09 · What figure_numbers.json records and what is asserted
- Chosen: `90_figures.py` reads every plotted value back from the matplotlib artists after drawing (Line2D xy, marker, face colour; LineCollection segments; axvspan polygon x range) and writes it to `docs/figures/data/figure_numbers.json`, together with the grid tile manifest (run, view, source path, source sha256, pixel box) and a PIL read-back pixel check. `figure_asserts.py` recomputes everything from `wp2_results_lib` (summary.json), `e0_vs_b0.json`, `RUNLIST_s05.txt` (L_hi by §5.2), `init_pairs.json`, `fixed_views.json` and decodes the grid PNGs itself (A1–A5). Negative controls `scripts/figure_asserts_negative_tests.sh`: 15 mutations (value, removed level, band → 0.354°, band removed, n = 1 marker, bar endpoint, B0 line, crossing, tile swapped in the manifest, tile sha, box shift, fig3 value, fig4 value, file hash, pixel-level tile swap in the grid PNG with the hash updated) — all caught.
- Not chosen: recording the input arrays (would not prove what is drawn); asserting on the image by pixel colour of markers (fragile).

## S09-3 · 2026-12-01 · s09 session · s09 · Figure layout choices
- Main figure: 3 rows (PSNR, SSIM, depth L1) × 2 columns (families), absolute metric values, so E0 and B0 are horizontal lines (B0 from `e0_vs_b0.json`); n = 3 = filled circle + min–max bar, n = 1 = open diamond; a thin line joins the means (no fit); the band is drawn in all three rows as the same ℓ range (defined by PSNR only; caption says so); PSNR row also has E0 − 1.0 dB (dash-dot) and the interpolated crossing (dashed). Translation ℓ_tol = 0.5 cm is the smallest plotted level, so the §7.2 band [smallest level, ℓ_tol] has zero width: drawn as such (plus the ℓ_tol line in both families), caption states it. Not chosen: widening the trn band to the axis edge (not the frozen definition); ΔPSNR on the y axis (absolute values keep E0/B0 visible).
- Artifact grid: two figures, 2a renders and 2b depth error (+ colour bar 0–0.5 m viridis, as exported), 3 views × 7 columns {E0, rot 0.25°/1°/4°, trn 0.5/4/16 cm, draw 0}, tiles placed at native 640×480 with `figimage` (no resampling), canvas padded to whole inches so the PNG size is exact; every tile asserted pixel-identical to the exported PNG. Not chosen: downscaled tiles (only source sha256 + position would be assertable).
- d_px figure: x = mean of `d_px_mean` over the draws of a level (log), y = mean ΔPSNR with min–max bars; both families on one axis (the only such figure, plan §2.4 / O5 a), caption says derived. Optional INIT figure (fig4) made: clean draw 0 / draws 1–2 / min–max bar vs the INIT run, PSNR and depth L1, one column per family; included in the asserts (A5).
- Captions in a new `## 10. Figures` / `## 10. 图` at the end of both result documents (§1–§9 unchanged except the §6 "Figures" placeholder, which now points to §10), so existing anchors stay.

## S09-4 · 2026-12-01 · s09 session · s09 · results_check.py extended for the figures (R1c, R9; R4 updated)
- Chosen: R1c = `figure_asserts.py` exit 0 (subprocess; `--fig-dir` for negative tests) + `figure_numbers.json` constants (E0, B0, 1.0 dB, ℓ_tol, L_hi, max level, crossing) = lib / `e0_vs_b0.json` / O11. R9 = §10 has captions 1–4 and the five image links in order; Figure 1 caption states E0/B0 values, the n = 1 levels, the band range or zero width as computed; Figure 2 caption names the grid columns in figure order and the view indices; Figure 3 says derived; Figure 4 names the INIT levels; per-caption numbers with counts equal in EN and ZH. R4: the "added in s09" requirement replaced by "§6 Figures points to §10" + the §10 heading. Caption numbers are covered by the unchanged R1 (no figure_numbers-only allowance was needed: every caption number is already a run-file value). Negative tests: "figures note removed" adapted to the new pointer; 11 new mutations (fabricated caption number, EN/ZH caption difference, n = 1 list, band → 0.354°, zero-width statement removed, grid column order, broken image link, caption removed, figure_numbers value / constant / tile run tampered).
- Not chosen: a WP1-style R1b allowance for figure_numbers values in the figure section (would widen R1 without need).

## O14 · 2026-12-01 · orchestrator · s09 review · s09 PASS
- Checked myself: `python3 scripts/results_check.py` exit 0 (94 checks, includes `figure_asserts.py`); opened `fig1_main_rot_trn.png` and `fig3_dpx_aux.png`: panels non-empty, log axes readable, n = 1 diamonds distinct, rot shading 0.125°–0.25°, 1-dB crossings labelled "interpolated", E0/B0 lines present, d_px figure labelled derived. Accepted S09-1…S09-4 (drawing on remote with the env's matplotlib, local stdlib asserts, results_check extended with R1c/R9).
- Accepted: translation panel has a zero-width shade (ℓ_tol = 0.5 cm is the smallest level), drawn as an ℓ_tol line with a caption note — this is the frozen §7.2 definition applied literally. Not chosen: extending the shade to the axis edge (not the frozen definition; would need a plan revision, gate 3); dropping the ℓ_tol marker for trn (hides that ℓ_tol exists).
- Accepted: full-resolution grid PNGs (~7 MB each) so that tiles can be asserted pixel-for-pixel; a reduced copy for the site is left to the user's delivery step.

## S10-1 · 2026-12-01 · s10 session · s10 · Audit: wording / caption fixes in both result documents
- Chosen (no number, run set, ℓ_tol, abrupt-drop verdict, frozen definition or protocol changed; `results_check.py` passes before and after): §2 "the option-A mechanism did not change the baseline" → "E0 agrees with B0 within these frozen tolerances" (A7-1); §6 `trn_16cm_d0` "more scattered saturated regions" → "several separate saturated regions" (A7-1/A7-2, removes an implicit cross-family comparison); §6 E0 "lowest-PSNR view of B0" → "lowest-PSNR of the three fixed views in B0" (A4-7; verified: over all 32 B0 views the lowest is index 8, 19.681 dB, not index 12, 20.405 dB); §3.2/§5 "verbatim" → "plan §7.2, translated" (ZH: "计划 §7.2 的转述", since the plan is Chinese; A4-4 re1), §5 now also states the tie-break and the "list the decreasing segments" clause of the frozen text (A4-4); §8 "Total GPU time" → "Total queue wall time", source line says queue 023356 ran two of its listed runs and 025832 the remaining ten, and that the 091132 log is only partially mirrored (values from the complete remote log via `queue_walltimes.json`) (A4-6); §1 E0's config differs from B0's only in the data path and the option-A dataparser normalization fields (run check C06) (A5); Figure 2 invalid pixels include non-finite rendered depth (A9-2); Figure 3 caption says INIT runs are not plotted (A9-3); ZH header "每个数字都有效" → "都纳入报告" (A7-2).
- Remote `docs/results.md` edited on the remote (backup `logs/s10/results.md.pre_s10`), then synced; ZH edited locally with the same changes.
- Not chosen: removing the §6/§7 visual descriptions (they are descriptive, spot-checked by A4-7 against the PNGs); repeating the n = 1 caveat in §9 (A7-1 optional; §5 already states it next to the verdict).

## S10-2 · 2026-12-01 · s10 session · s10 · Audit: check-script hardening (results_check.py R1d/R10, figure_asserts.py A0)
- Chosen: new `results_check.py` R10 run integrity over all 43 runs from the mirror (summary / render_export / depth_metrics / names.txt / check_condition_pre: 32 test views = WP1 split test list, every GT RGB and GT depth hash flag, pose_transform_is_none, P01–P10, C03/C11/C15/C18), which makes the run-level evidence for A1/A2 explicit and non-vacuous in one place; R1d rejects number forms the R1 tokenizer cannot read; R1 and R7 fail when they find nothing (R7 per document); `figure_asserts.py` A0 = B0 values from `e0_vs_b0.json` equal the raw WP1 `B0_A/summary.json` (A9-1) and every "all points on the line" check requires a non-empty line (A10); both `--json` outputs record sha256 of the scripts and inputs (A10). No gate loosened: every previous check is unchanged.
- Not chosen: changing the remote pipeline scripts `11_check_condition.py` / `30_render_test.py` / `40_depth_metrics.py` (A1/A2 suggestions): they produced the 43 runs, their hashes/mtimes are part of the provenance (all mtimes before the first training run 02:16:33, except `collect_run.py` = S05-1), and a post-hoc change would need re-running to mean anything; the same properties are now checked on the recorded outputs by R10. Not chosen: context-sensitive number matching in R1 (A10; R2 already pins every table line, prose numbers stay context-free — recorded as residual WARN). Not chosen: adding per-script hashes to the remote `run_meta.json` files (would rewrite run records; A5 residual WARN, mtimes recorded in the audit instead).

## S10-3 · 2026-12-01 · s10 session · s10 · Audit: new negative controls and the remote 04_guard_check.sh fix
- Chosen: `results_check_negative_tests.sh` + R1d ".5" mutation, R7 "all links removed" (vacuity), 11 R10 run-file mutations on a copy (`--runs-root`); `figure_asserts_negative_tests.sh` + 4 empty-geometry mutations and a tampered raw B0 summary (`--b0-summary`). Remote `scripts/04_guard_check.sh` line 33: env-fingerprint mismatch now exits 3 (A8; was `diff && echo`, which continued under `set -e`); backup `logs/s10/04_guard_check.sh.pre_s10`. Its only use (s01, `logs/env/04_guard_check_20261201_010328.log`) printed "GUARD OK after verify", so no past mismatch was hidden; not re-run (would need the s01 verify log context; queue guards use `05_guard_now.sh`, which already exits 3).
- Not chosen: a raster check of Figures 1/3/4 (A10 optional; they are checked through the read-back manifest + PNG sha256, stated in the figure_asserts header).

## O15 · 2026-12-01 21:00 · orchestrator · s10 · Audit paused on the Codex usage limit
- Situation: s10 first round 20 items (6 PASS / 12 WARN / 2 FAIL / 0 ERROR); all findings verified by s10, fixes are wording/captions/check scripts + remote `04_guard_check.sh` exit code (S10-1…S10-3); no number, run set, ℓ_tol, abrupt-drop verdict, frozen definition or protocol changed → gate 4 not triggered. Re-audit stopped after 7 items (A1 WARN, A2/A4-4/A4-6/A4-7/A7-1/A7-2 PASS) on a Codex usage-limit error (A4-5 re1, retry after 22:31).
- Orchestrator check: re-ran `scripts/results_check.py` → exit 0, 102/102; negative-test files NOT-CAUGHT 0 (44/44, 20/20); `git status` shows only wp2-pose-jitter/ and root CLAUDE.md (expected).
- Chosen: mark s10 PAUSED, not DONE; ask the user whether to resume the remaining 13 re-audits in the same session after the quota resets.
- Not chosen: (a) accept the audit as is (13 items unconfirmed after file changes, A4-5 ERROR); (b) re-audit with another reviewer (not the frozen reviewer setup); (c) self-review the fixes in place of Codex (same-model review, against the cross-model rule).

## O16 · 2026-12-01 21:05 · orchestrator · s10 · Continue locally while `tool` is unreachable
- Situation: `ssh tool` refused (port 9999); Codex quota resets after 22:31.
- User's instruction (verbatim): "那先把本地能做的做完，然后做完之后等我说什么时候tool能重新连上" (English: first finish what can be done locally; after that, wait until I say when tool can be reached again).
- Chosen: at 22:37 tell s10 to finish the re-audit from the local `remote-mirror/` (no sync). Any fix that would touch the remote English doc or the figures is done locally (Chinese doc, check scripts) where possible and listed as "pending tool"; the mirror is never edited to stand in for the remote. After that, wrap up locally and wait for the user to say `tool` is back.
- Not chosen: (a) wait for `tool` before resuming (the re-audit does not need it); (b) edit the English doc in the mirror and push it later (the mirror would no longer equal the remote, against the pull-only backup rule).

## S10-4 · 2026-12-01 · s10 session · s10 · Re-audit after the Codex quota stop; tool host unreachable
- Codex threads of round 1 were lost (MCP restart: "Session not found"), so every later re-audit runs in a new thread that is given the previous conclusion file and the changed lines only (chunked-audit §4.3); model gpt-5.6-sol passed explicitly again.
- The remote host `tool` is unreachable (ssh refused), so the English master `docs/results.md` cannot be edited and the mirror is not edited as a stand-in. Fixes found in the re-audit are applied to the Chinese document now and listed with their exact English text in `orchestration/s10_report.md` ("待 tool 恢复"): A4-5 (§7 fixed-view bullet: "visually very similar"; INIT L_hi V-mid yellow area "slightly more overall, at different places", positions corrected — verified by per-quadrant yellow-pixel fractions of the four V-mid depth-error PNGs: rot TL 0.378 → 0.411, TR 0.146 → 0.104; trn TL 0.484 → 0.453, BL 0.187 → 0.274) and A4-1 (§1: config differs "only in the run name, the data path and …", C06 lists experiment_name). Until then EN and ZH differ in these two sentences (no numbers involved; results_check passes).
- A10 re1: R1d no longer rejects lowercase "1e3" (readable by R1, which then requires a source value — not a loosening of any value check); `figure_asserts.py` JSON hashes now cover every summary.json, fixed_views.json and grid source tile it reads; negative controls + 2 R1d ("1E-3", decimal comma) and + 3 R10 (missing plan_checks / per_frame / n_test_views). A5 optional: `refine-logs/audit/s10_script_provenance.json` (mirrored script mtimes + sha256, S05-1 diff of collect_run.py).
- Not chosen: per-run script hashes written into run_meta (rewrites run records), context-sensitive prose-number matching and raster checks of Figures 1/3/4 (residual WARN A10, documented).
- A10 re2 (FAIL → fixed): R10 now also requires the run directories with a `summary.json` under `--runs-root` to be exactly the 43 runs (none missing, none extra), so the negative-test copy drives the enumeration; + 2 controls (a run's `summary.json` removed; an extra run directory). results_check 103 checks. Not a loosening: every earlier R10 condition is unchanged.

## O17 · 2026-12-02 · orchestrator · s10 · Accept s10 as DONE (WARN) with a "pending tool" list
- Verified: 49 audit files, each with a parsed verdict, threadId and scope sha256 (A4-5_re1 = the quota ERROR, retried in `_re1_retry`); final 17 PASS / 3 WARN (A5, A8, A10), each WARN with a recorded reason accepted by the auditor; orchestrator re-ran `scripts/results_check.py` → exit 0, 103/103; negative-test files NOT-CAUGHT 0; `EXPERIMENT_AUDIT.json` overall WARN; `git status` only wp2-pose-jitter/ + root CLAUDE.md; Chinese §7 fixed-view line 281 already corrected.
- Gate 4 not triggered: no number, run set, ℓ_tol, abrupt-drop verdict, frozen definition or protocol changed.
- Chosen: mark s10 DONE (WARN); keep the s10 report's "待 tool 恢复" items 1–5 as an open orchestrator task, to run when the user says `tool` is back (per O16). Until then EN and ZH differ in two number-free sentences.
- Not chosen: (a) keep s10 open until `tool` returns (all audit work is done; only a mechanical edit + sync remains); (b) patch the mirror copy of results.md (would break mirror = remote).

## S10-5 · 2026-12-02 · s10 executor · Pending-tool items after the host came back
- Done: backup `logs/s10/results.md.pre_s10b`, applied the two planned English sentences (A4-1 §1 line 25, A4-5 §7 lines 360-363) with `logs/s10/s10b_edit_results.py` (each replacement must match exactly once), synced, reran both checks and both negative-control scripts straight into `refine-logs` (103/103, 106/106, 51/51 + 20/20, NOT-CAUGHT 0; all JSON sha256 match), confirmed the `04_guard_check.sh` fix in the mirror.
- Re-audit scope chosen: A8 re2 (the item that waited on the sync), A4-1 re3 and A4-5 re3 (their EN text), A7-1 re2 (EN wording). All PASS.
- Not chosen: (a) re-running every item whose scope sha of `remote-mirror/docs/results.md` changed (A4-2, A4-3, A4-6, A4-7, A5, A6, A9-2…A9-4): the diff is only lines 25 and 360-363 (§1, §7), outside their sections and captions; (b) A7-1 re2 optional wording "… area than the corresponding clean map": the bullet already states the INIT-vs-clean comparison, and changing EN would need ZH and another round for no change in meaning.
- No number, run set, ℓ_tol, verdict, frozen definition or protocol changed. A8 → PASS; residual WARN A5, A10.

## O18 · 2026-12-02 · orchestrator · s10 · Pending-tool list done; WP2 s00–s10 closed
- Verified: remote `wp2/docs/results.md` sha256 7a38e086… = mirror; both English sentences present (§1 "only in the run name, the data path…", §7 fixed-views line); backups `logs/s10/results.md.pre_s10{,b}`, `04_guard_check.sh.pre_s10`; mirror `04_guard_check.sh` line 33 exits 3 on mismatch, remote sha = mirror; `results_check.py` exit 0 (103 checks); negatives NOT-CAUGHT 0; A8_re2, A4-1, A4-5, A7-1 re-reviews PASS; `EXPERIMENT_AUDIT.json` overall WARN (A5, A10 residual).
- Chosen: s10 DONE (WARN); WP2 pipeline s00–s10 complete; commit, delivery docs (environment/training/discussion) and site left to the user.
- Not chosen: further rounds on A5/A10 (auditor accepted the recorded reasons; closing them needs re-recording run metadata or a raster checker for Figures 1/3/4, outside the frozen scope).
