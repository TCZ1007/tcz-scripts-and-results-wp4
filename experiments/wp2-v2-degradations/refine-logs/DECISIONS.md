# WP2 v2 decisions log

Every decision taken during the orchestration (by the user, the orchestrator or a step session), with the options not
taken and why. Format: ID · date · who · step · decision · alternatives · reason · made before/after seeing which data.
User decisions taken at the start (WP2_v2_PLAN §1 D1–D9, §14 defaults F1–F5, start answers U1–U6) are listed in
[../REQUIREMENTS.md](../REQUIREMENTS.md) §3 and are not repeated here. IDs: `S<step>-n` for step sessions, `O<n>` for the orchestrator.

## S00-1 · 2026-12-02 · s00 session · s00 · One sync script for both hosts, pilot filters kept
- Chosen: `scripts/sync_from_tool.sh` loops over `tool` (`/home/ryan/ws/vamr/wp2v2`) and `va` (`/mnt/public/users/va/vamr/wp2v2`) into `remote-mirror/tool/` and `remote-mirror/va/`; per host the pilot's filters (scripts/ logs/ docs/ README, small text files of data/ at any depth, `*.npz` ≤ 1M, run metadata of outputs/, 50M per-file cap), `REMOTE_INVENTORY.txt` per host, one `remote-mirror/SYNC_LOG.txt`. `__pycache__/` skipped. The remote inventory command runs through `bash -s` so tool's zsh login shell and va's bash run the same code. Name kept (`sync_from_tool.sh`) for the root convention; `scripts/sync_from_tool.sh va` syncs one host.
- Alternatives: (a) two scripts (`sync_from_tool.sh`, `sync_from_va.sh`) — duplicated filters drift apart; (b) one mirror tree for both hosts — runs of the same scene on two hosts could overwrite each other's logs with the same relative path.
- Reason: brief s00 (both hosts, pull-only, no delete); per-host trees keep provenance obvious. Layout of data/outputs is decided in s02/s03, which may narrow/extend the filters (record the change).
- Made before any wp2v2 data.

## S00-2 · 2026-12-02 · s00 session · s00 · `sealed/` folders are never pulled
- Chosen: `--exclude='sealed/'` on every rsync; the script fails (exit 3) if a `sealed` directory appears in the mirror; `REMOTE_INVENTORY.txt` lists sealed folders with sizes only. Checked locally with a fake tree (a `sealed/test_metrics.json` was not copied). After `test_opened.json` exists (s11) the exclude may be dropped, recorded as a new decision.
- Alternatives: (a) pull everything and rely on "do not open" — the files would sit next to the validation results and could be read by any later session or script by accident; (b) pull sealed files encrypted/zipped — extra machinery for no benefit.
- Reason: PLAN §9 / RB §2 "Final test": test metrics and renders stay unopened until the manifest lock.
- Made before any wp2v2 data.

## S00-3 · 2026-12-02 · s00 session · s00 · How the old attempt was moved aside
- Chosen: on each host `mv <root>/wp2v2 <root>/wp2v2_attempt1_20261202` (rename in the same file system; nothing copied or deleted), after checking that no tmux session, process (pgrep) or own process cwd/open file used the folder; before the move a list of every entry (type, mode, size, mtime, path) + sha256 of every regular file; after the move every sha256 re-checked in the new location (tool 1239/1239, va 11/11 OK). Script `wp2v2/scripts/s00_move_attempt1.sh` (run via stdin because the workspace did not exist yet, copy stored afterwards). Permissions not changed: "read-only" is a rule in CLAUDE.md, not `chmod`.
- Alternatives: (a) `chmod -R a-w` on the attempt folder — also changes mtimes/perms of a folder the user wants kept as reference and complicates a later clean-up by the user; (b) tar the attempt into one archive — on va's network FS and tool's 687 MB this copies data for no gain.
- Reason: user decision U3; inventory + sha256 let s03 verify any file it wants to reuse.
- Made before any wp2v2 data.

## S00-4 · 2026-12-02 · s00 session · s00 · How "lock-equal on both hosts" was checked
- Chosen: on each host, with `CUDA_VISIBLE_DEVICES=""`, re-run the pilot's lock commands (`conda list --explicit --md5`, `conda list`, `python -m pip freeze`) into `wp2v2/logs/env/s00_lock_nerfstudio_wp2_*_<host>.txt` and compare with tool's pilot lock (`tool:wp2/logs/env/lock_nerfstudio_wp2_{conda_explicit,pip_freeze}.txt`; on va the copy in `_host/tool_locks/wp2/`, same sha256 `c3723b15…` / `e4b73a31…` as on tool): pip freeze after replacing the two workspace roots and the two miniforge roots by placeholders; conda packages as sorted `file name#md5` (channel URL removed). Both hosts: IDENTICAL / IDENTICAL. Versions read with `importlib.metadata`; gsplat is not imported (importing it removes/creates a lock file in the JIT cache, fact F8).
- Alternatives: (a) only read va's `_host/logs/align_to_tool_locks_*.log` — its "conda packages vs tool" block for `nerfstudio_wp2` prints a diff (it compared a lock with `#md5` against one without), so it is not by itself evidence of equality; (b) compare `conda list --explicit` with URLs — URLs depend on the channel mirror used at install time, not on the package bytes (on these two hosts they happen to match: 24 conda-forge + 48 `nvidia/label/cuda-11.8.0` entries on both, logged).
- Reason: brief s00 §5; a fresh comparison on the current env state is stronger than an earlier log.
- Made before any wp2v2 data.

## S02-1 · 2026-12-02 · s02 session · s02 · Perturbation parametrisation, start probe, ceilings, coarse levels (open item 1) — level spacing **pending orchestrator confirmation**
- Chosen: definitions, units, requested vs realized quantities as in EXPERIMENT_PLAN §4.2–4.3; start probe = RB step 1 written as an algorithm (8 probe frames at positions round(i·(n−1)/7), quarter-octave ladder 2^{m/4} from 20 octaves below the native ceiling, images ≥ 0.5 DN RMS, geometry d̄ ≥ 0.5/ḡ px, explicit stop/error cases, exact native ceiling probed last) (§4.4); RB configured ceilings adopted in full, rotation/translation σ read as our RMS axis, plus d̄ ≤ W/4 for the 4 geometric kinds (§4.5); coarse levels **option A**: 6 levels geometrically spaced from the probe start ℓ0 to the ceiling, r = (ℓ_ceil/ℓ0)^{1/5}, ℓ_0 rounded up, ℓ_5 down, all re-measured after rounding; stride {2,4,8,16,32,64} (§4.6).
- Alternatives: (B) PLAN literal ℓ0·2^j — with ḡ ≈ 5.3–5.7 DN/px the geometric start is ≈ 0.09 px, so 6 doublings span only 32× (rotation ≈ 0.01→0.3°, translation ≈ 0.04→1.3 cm, noise 0.5→16 DN) and would miss the pilot's 1–2° drop and most onsets; (C) 2× steps up to the ceiling (≈ 9–12 levels per kind, ≈ +150–200 runs).
- Reason: PLAN §5's three requirements (resolvable start, 2×, reach collapse) cannot all hold; A keeps the RB start rule, the RB search bounds and D6's 6 × 2 budget; one geometric midpoint gives √r ≈ 1.5–2.1× onset resolution (≈ RB doubling). Costs written in §4.6 (coarser bracket, possible jump over a narrow transition, top levels may all be collapsed).
- Status: plan frozen as A; switching to B/C is a plan revision that must happen before s03 writes `levels.json`. Escalated in `orchestration/s02_report.md` "需要决定".
- Made before any WP2 v2 data (facts used: mean luma gradient of 8 clean WP1 fr3 / raw fr1 training frames, read-only).

## S02-2 · 2026-12-02 · s02 session · s02 · Criteria (a)(b)(c), vote table, onset/collapse, calibration and test rule (open item 2)
- Chosen: (a) RB formulas exactly (LOO over 5 four-reference sets, q_min, w = max(q_range, 1/|V|), poor = degraded ∧ mean SSIM ≤ c_poor = m_min − m_range ∧ q ≤ q_low + w); vote "lead by two" with the table for n = 0…4 (n = 0 → missing); onset (ℓ_S, ℓ_D], collapse = first of two adjacent reproducibly poor levels; missing levels skipped, "insufficient evidence" wording; non-finite metric rules (§6.2–6.4). q_low frozen once on the final val run set into `val_frozen.json`. Calibration locked in s06 from the 5+5 va clean refs per scene before any perturbed run is scored (§6.5). Test: per-view references from the clean refs' test metrics, global thresholds (q_min, w, c_poor, q_low, qd_min) from val unchanged (RB); the relative ΔSSIM variant only as an exploratory column (R23). (b) pilot's frozen 1 dB definition with log-severity interpolation and degenerate cases (§6.6). (c) MAE ≤ worst reference **and** coverage ≥ lowest reference coverage, LOO averaged, MAE-only column kept (§6.7).
- Alternatives: (i) RB's "add repeats up to five" — not possible with one densify round (D6), stated as R6 wording consequence; (ii) poor threshold relative to the test clean mean (first draft) — dropped after Codex P2: it shifts a decision cutoff with test data; (iii) MAE-only depth pass — can "improve" when coverage collapses.
- Reason: RB §2 and code check 4; PLAN §9; Codex P2 (FAIL → re1 FAIL → re2 WARN → re3 PASS).
- Made before any WP2 v2 data.

## S02-3 · 2026-12-02 · s02 session · s02 · Densify round as a deterministic algorithm (open item 3)
- Chosen: §7.1–7.2 pseudocode on the coarse val verdicts (fixed arm, primary score): case A (bracket) → midpoint k=0,1,2 + third repeat at both ends (A1/A2), or ends + k=2,3 on ≤ 2 mixed levels between (A3); case B (degraded without stable below) B0/B1; case C (no degraded) k=2,3 on ≤ 3 mixed levels (C1) or none (C2) with the strongest evaluable level; case D all missing; ≤ 6 runs per kind; midpoint = round3(√(ab)) only if the realized gap ≥ 2·ℓ0 and the end ranges do not overlap, stride = nearest distinct integer; dedupe by (level, k) and input hash, in list order; every stop reason written to `densify_plan_<scene>.json` and `decisions.jsonl`.
- Alternatives: (a) PLAN text only (midpoint + third repeats) — undefined when there is no bracket or there are mixed levels; (b) adding only a third repeat to a 1–1 level — cannot change a mixed verdict (2–1 stays mixed), so mixed levels get two extra repeats.
- Reason: brief s02 item 4 (orchestrator must compute the next run list without judgment); RB step 2; Codex P2.
- Made before any WP2 v2 data.

## S02-4 · 2026-12-02 · s02 session · s02 · Seed semantics (open item 4, R18)
- Chosen: repeat k / clean ref k: `--machine.seed k` and `--pipeline.datamanager.train-cameras-sampling-seed k`.
- Alternatives: (a) only machine.seed = k, sampling seed default 42 — clean refs would differ only in init quaternions, random background, split sampling and GPU noise; the clean band of (a) would be too narrow; (b) also vary data-loading worker seeds — not exposed / not needed.
- Reason: source fact F2 (camera order uses its own Random(42)); D3 "training seed k" should cover the training randomness. One documented, uniform config change. GPU non-determinism (WP1 B0b − B0 = −0.04 dB) means pairing is not bitwise. Codex P3: no finding.
- Made before any WP2 v2 data.

## S02-5 · 2026-12-02 · s02 session · s02 · Normalization (open item 5, R15)
- Chosen: per scene, nerfstudio's own `auto_orient_and_center_poses(method="up", center_method="poses")` on the clean **training** cameras (float32), s = 1/max|t'|; applied to all frames and the PLY in the files; dataparser `none/none/False/scale s` (pilot option A mechanism). Negative control N2 with a fixed vector.
- Alternatives: (a) reuse WP1 T_B0 for fr3 — computed from all 249 frames incl. test (fact F3); (b) dataparser defaults per condition — perturbed poses would move held-out cameras and the scale; (c) a plugin — code in the training path.
- Reason: RB code check 5; PLAN §2. Codex P3: no finding.
- Made before any WP2 v2 data.

## S02-6 · 2026-12-02 · s02 session · s02 · fr1 undistortion and data checks (open item 6, R4)
- Chosen: TUM fr1 K and D read as OpenCV (k1,k2,p1,p2,k3), `getOptimalNewCameraMatrix(alpha=0)` + crop to roi, RGB INTER_LINEAR, depth INTER_NEAREST with the same map, no depth rescale; generated once on tool, copied byte-identically to va; checks D01–D08 incl. a map-vs-independent-distortion-model check (≤ 0.01 px) with a swapped-coefficient negative control; selection gate 200–400 frames, association fraction recorded only (≈ 0.935 by a read-only count, so the old attempt's 0.95 gate is not used).
- Alternatives: (a) keep K for the output (black borders would be trained as black); (b) alpha=1 (invalid pixels); (c) undistort on each host (cv2 float paths may differ across CPUs); (d) apply TUM's ≈ 1.035 depth correction — not part of the plan; the clean-check depth-ratio gate (±5 %) will expose a scale issue and we stop rather than correct.
- Reason: PLAN §2 (fr1 is distorted, fr3 is not); reproducibility across hosts.
- Made before any WP2 v2 data.

## S02-7 · 2026-12-02 · s02 session · s02 · Metric implementation (open item 7)
- Chosen: splatfacto's own `get_image_metrics_and_images` (torchmetrics PSNR, pytorch_msssim SSIM, torchmetrics LPIPS AlexNet) on float renders, called per held-out view by our evaluator (no ns-eval); our depth metrics per PLAN §9.
- Alternatives: WP1/pilot chain (rendered PNGs + official 3DGS `metrics.py`, LPIPS-VGG) — second env, 8-bit + padding differences, extra weights.
- Reason: one env, one call, identical to nerfstudio's eval; v2 numbers are a new baseline (WP1/pilot only as reference, stated). Codex P3: no finding.
- Made before any WP2 v2 data.

## S02-8 · 2026-12-02 · s02 session · s02 · SO3xR3 evaluation, alignment, export, ATE/RPE (open item 8)
- Chosen: unaligned = dataparser poses (fact F1); aligned = render held-out views at A⁻¹·c2w_gt with A = `align_se3`(model training cameras → clean, no scale, degenerate-case handling); primary score = aligned for the 4 pose kinds (both arms), A = I exactly for everything else; export via nerfstudio `collect_camera_poses` in-process, joined by file name, converted with (T, s) back to metric OpenCV; cross-check against `pose_adjustment` + `exp_map_SO3xR3`; ATE (trans/rot after A) and RPE (consecutive training frames) before/after.
- Alternatives: (a) unaligned as primary — drift kinds would mostly measure a global misregistration; (b) apply the optimized offsets to held-out views — not possible without changing nerfstudio (F1) and would use training-only parameters for unseen views.
- Reason: PLAN §7, RB §2 "same training-camera rigid alignment in both arms, keep unaligned scores". Codex P3: alignment and conversion correct.
- Made before any WP2 v2 data.

## S02-9 · 2026-12-02 · s02 session · s02 · JIT cache (open item 9)
- Chosen: after `conda activate`, the wrapper sets `TORCH_EXTENSIONS_DIR=<wp2v2>/.torch_extensions/<host>_gpu<physical>` (one per slot), cold-compiled once per slot in s05, cache-hit check per run.
- Alternatives: (a) share the pilot directory (writes into read-only pilot data; two va jobs race on the lock file, fact F8); (b) compile per job (time); (c) clone a new env (not needed).
- Reason: read-only rule + race avoidance without touching the env. Codex P3: safe.
- Made before any WP2 v2 data.

## S02-10 · 2026-12-02 · s02 session · s02 · Hosts, queue, cross-host criterion, disk (open item 10, R11, R16)
- Chosen: 3 slots (tool_gpu0, va_gpu6, va_gpu7), one job each; deterministic LPT-style assignment `assign_queue.py` with fixed tie order; constraints: calibration clean refs on va, cross-host refs on tool, **all so3 runs and their fixed partners on va**, pairs move only between va GPUs; cross-host pass ⇔ ≥ 4/5 tool clean refs stable by (a) under va calibration and tool mean val PSNR within [va min − range, va max + range]; fail → scene va-only; disk: start gate = assigned runs × measured footprint × 1.5 + 30 GB (va also ≥ 150 GB), stop < 30 GB; image-kind training images may be deleted after all uses (manifest kept, regenerable).
- Alternatives: (a) work-stealing queue across hosts (no shared FS, tool cannot reach va); (b) a cross-host test for so3 too (+10 runs; not in F5); (c) RB 150 GB start gate on tool (138 GB free).
- Reason: D5, F5, RB §3; Codex P3 (FAIL → re1 WARN → re2 PASS) made the so3-on-va and pair-move rules explicit.
- Made before any WP2 v2 data.

## S02-11 · 2026-12-02 · s02 session · s02 · Training-time val evaluation (open item 11)
- Chosen: keep splatfacto defaults (eval image every 100 steps, all val views every 1000 steps), log-only, cost reported; never used for decisions.
- Alternatives: disable via a large `steps_per_eval_all_images` — a non-default setting without a recorded need.
- Reason: no tuning; it does not touch test (fact F7).
- Made before any WP2 v2 data.

## S02-12 · 2026-12-02 · s02 session · s02 · Representative views (open item 12)
- Chosen: per held-out split, V-near / V-far = smallest / largest median valid GT depth, V-mid = median depth closest to the split's median of medians; ties → smaller index; locked in `views.json` with the split.
- Alternatives: pilot rule (V-mid by B0 PSNR) — needs a trained model; manual choice — not reproducible.
- Reason: data-only, frozen before any run.
- Made before any WP2 v2 data.

## S02-13 · 2026-12-02 · s02 session · s02 · Reuse of the old attempt (open item 13)
- Chosen: no code or derived file is reused as is; s03 may port functions only through its own Codex code review with provenance in the file header; the fr1 archive is reused after sha256 + tree-digest checks; the old fr3 split files are only compared with the regenerated ones (recorded).
- Alternatives: reuse `v2_*.py` directly — not reviewed (U3).
- Reason: U3.
- Made before any WP2 v2 data.

## S02-14 · 2026-12-02 · s02 session · s02 · Run list, budget and cut rule (open item 14)
- Chosen: ≤ 438 30k-step runs (fr1 ≤ 231, fr3 ≤ 207; 342 without densify) + 4 short smoke + 3 timing runs; ≈ 16.8 h idealized 3-slot wall time, ≈ 21.4 h va-only (assumed 6/10 min per run, updated after s05). PLAN §10 cut order kept but **not applied by default**; considered only if the s05 projection exceeds 34 h (2× PLAN estimate), decided and logged by the orchestrator.
- Alternatives: apply cuts to fit one day — contradicts U5.
- Reason: U5; PLAN §10.
- Made before any WP2 v2 data.

## S02-15 · 2026-12-02 · s02 session · s02 · Random streams and deterministic kinds
- Chosen: `PCG64(SeedSequence(20261202, spawn_key=(scene_id, kind_id, k[, j])))`, frozen draw shapes/order; CRN across levels; drift_scale, drift_yaw, blur have no random numbers (repeats differ only in the training seed), stride repeat k = offset k mod s.
- Alternatives: random drift direction/sign per k — adds a second factor to the drift axis; numpy legacy seeding — no independent per-kind streams.
- Reason: PLAN §8 / RB (separate stream per seed and disturbance); pilot S02-2 (CRN).
- Made before any WP2 v2 data.

## S02-16 · 2026-12-02 · s02 session · s02 · Joint axes rule (fr1)
- Chosen: from fr1 fixed-arm **coarse** verdicts: (ℓ[jS], ℓ[jD]) if both exist; only jD → (ℓ[jD−1], ℓ[jD]) (jD = 0 → ℓ[0], ℓ[1]), flagged; no jD → (ℓ[4], ℓ[5]), flagged; missing single runs make that quartet incomplete; interaction ⇔ two complete same-seed quartets with |I_k| > clean SSIM range and the same sign.
- Alternatives: use densified verdicts (would delay s10 and PLAN §8 says coarse grid); RB's halving/refinement follow-up (R10, not run).
- Made before any WP2 v2 data.

## S02-17 · 2026-12-02 · s02 session · s02 · Where data are generated
- Chosen: clean scene data once on tool, copied to va with sha256 check; condition data on the training host only if s05 shows byte identity across hosts, otherwise only on va and copied.
- Alternatives: tolerance-based acceptance of cross-host differences (first draft) — replaced after Codex P3 optional fix; everything on one host and copied — large transfers through the local relay if not needed.
- Made before any WP2 v2 data.

## S02-18 · 2026-12-02 · s02 session · s02 · Failure handling
- Chosen: retry once with the same seed; never a replacement seed; repeat recorded as missing; clean refs must be completed; check failures stop the queue.
- Alternatives: RB replacement seed — breaks the k pairing (D3).
- Made before any WP2 v2 data.

## S02-19 · 2026-12-02 · s02 session · s02 · Code transfer tool → va
- Chosen: scripts written on tool, copied byte-identically to va through the local relay (tool cannot resolve `va`), host-independent paths; equal sha256 of every script on both hosts is a gate before each step.
- Alternatives: write code on both hosts separately (drift); path substitution as in va's `_host` setup (changes bytes, breaks per-run script hashes).
- Made before any WP2 v2 data.

## O1 · 2026-12-02 · orchestrator · s02 sign-off · Coarse level spacing (R19, S02-1)
- Chosen: option A — 6 levels geometric from the RB resolvable start ℓ0 to the RB configured ceiling (r ≈ 2.3–4.5), stride {2,…,64}; plan §4.6.
- Alternatives: B (PLAN literal 2× × 6 levels: covers only 32×, pilot's rotation drop at 1–2° and collapse at 4° fall outside the range, most kinds would end "not observed"); C (2× up to the ceiling, ~9–12 levels per kind, ≈ +150–200 runs, ≈ +7 h idealized).
- Reason: keeps the user's decision D6 (6 levels × 2 repeats + one densify round) and the budget while still covering onset and collapse; the coarser bracket (≈ √r after densify) is reported as a limitation. C remains open to the user until s03 writes `levels.json` (no data exists before then).
- Made before any WP2 v2 data.

## O2 · 2026-12-02 · orchestrator · s02 sign-off · Acknowledged s02 choices
- S02-4 (`train_cameras_sampling_seed` = k as well as `machine.seed`): accepted; one recorded config change, needed so that "seed k" changes the camera order (s00 fact F2).
- S02-2 / R23 (test poor cutoff = absolute val cutoff, RB literal): accepted.
- S02-10 / R29 (all `so3` runs and their `fixed` partners on va): accepted; avoids extra cross-host `so3` references.
- Made before any WP2 v2 data.

## O3 · 2026-12-02 · orchestrator · gates · User waived gate 2 (before first GPU run)
- User (chat, 2026-12-02): "如果上GPU可以加快进程，你随时可以上GPU".
- Consequence: after s04 passes the orchestrator review, s05 (smoke + timing) starts immediately; remaining gates: audit FAIL changing numbers/protocol (4) and commit/publish (5). Escalation rules of the skill (third-party code, system changes, clearly more GPU than planned) still apply.
- GPU work cannot start earlier than s05: no training wrapper/eval code exists before s04 (plan §10).

## S03-1 · 2026-12-02 · s03 session · s03 · Clean frames in the workspace; conditions reference them by relative path
- Chosen: the selected clean frames live in `data/<scene_dir>/frames/{rgb,depth}/` (fr3: byte copies of WP1's raw files, sha256 checked against WP1 `CONVERT_MANIFEST`; fr1: undistorted + cropped, plan §2.2). Every condition directory is exactly two levels below the scene dir (`data/<scene_dir>/<group>/<name>/`), and `transforms.json` references unchanged frames as `../../frames/...`; only perturbed training images are files inside the condition. No symlinks.
- Alternatives: (a) per-file or directory symlinks to WP1's raw data (pilot) — absolute targets differ between tool and va, so condition trees would not be host-independent; (b) copy every frame into every condition — ~100–200 MB per pose/stride condition for nothing.
- Reason: host-independent bytes (S02-17/S02-19), the held-out entries of every condition are byte-identical (P01), nerfstudio's `_get_fname` resolves `data_dir / file_path` with `..` (checked by N1 on every condition).
- Made before any training; the WP1 frames are only read.

## S03-2 · 2026-12-02 · s03 session · s03 · Directory and condition names
- Chosen: scene dirs `data/fr1_desk/`, `data/fr3_long_office_household/` (plan §2.2 path); condition name `<scene>_<kind>_<level><unit>[__<kind2>_…]_k<k>`, level as a positional decimal with `.`→`p`; the `_k<k>` suffix only for kinds whose inputs depend on k (pose_rot, pose_trans, exposure, noise, stride). drift_scale, drift_yaw and blur conditions are shared by all repeats (their inputs do not depend on k, S02-15); the run (s04) still carries k in its own name and seeds. Clean = `<scene>_clean`.
- Alternatives: always `_k<k>` — identical condition trees built twice (blur is the most expensive kind).
- Made before any training.

## S03-3 · 2026-12-02 · s03 session · s03 · N1 dataparser check without importing the splatfacto method config
- Chosen: `tyro.cli(tyro.conf.FlagConversionOff[NerfstudioDataParserConfig], default=NerfstudioDataParserConfig(load_3D_points=True))` with `--data <cond>` + the 4 plan §2.4 options, i.e. the dataparser exactly as splatfacto configures it (`method_configs.py:602`), parsed like ns-train (FlagConversionOff); `get_dataparser_outputs` for train/val/test.
- Alternatives: the pilot's full `AnnotatedBaseConfigUnion` path — imports `nerfstudio.models.splatfacto` → gsplat, which the brief forbids before s05 (JIT cache, fact F8).
- Consequence: the complete ns-train config (method, seeds, camera optimizer) is checked by s04/s05 (config whitelist), not here.

## S03-4 · 2026-12-02 · s03 session · s03 · What pert.npz stores
- Chosen: clean and input poses (float64) of all training positions, kept positions, z for pose_rot/pose_trans, z/g/ĝ for exposure, per-frame blur records; NOT the noise fields z (H×W×3 per frame ≈ 1.4 GB per condition). The noise draw is regenerable from its stream (plan §4.1) and P03 regenerates every noisy image pixel-exactly.
- Alternatives: store z for noise (disk), store nothing (P03 needs the poses/z to bind transforms.json).

## S03-5 · 2026-12-02 · s03 session · s03 · ĝ (exposure, record only)
- Chosen: ĝ_j = median over mid-tone values of log₂(L_out/L_clean), mid-tone = 8-bit value in [16, 239] in BOTH the clean and the output image (per value, per channel); NaN if no such value (counted). Record only (pert_stats `max_abs_g_hat_minus_g`); never gates or schedules; the offline known-answer test requires |ĝ − g| < 0.01 EV on synthetic mid-tone images.
- Alternatives: [32, 223] or luma-based mid-tones — same purpose; plan §4.2 left the band open (Codex C2).

## S03-6 · 2026-12-02 · s03 session · s03 · Probe: frames without kept points above the first ceiling crossing
- Facts (dry run, before any lock): for drift_yaw on both scenes, at yaw rates far above the first candidate with d̄ > W/4 (fr3: first crossing 2 °/m, first empty probe frame at 11.3 °/m; fr1: 3.36 vs 22.6 °/m) a probe frame has every point at projected depth ≤ 0.1 m, which plan §4.4 lists as a stop case.
- Chosen: the stop rule is applied strictly to the start probe and to every candidate up to and including the first d̄ > W/4 crossing (everything that determines ℓ0 and ℓ_ceil); candidates above the first crossing are only recorded for the complete table (plan §4.5 "整张探测表记录下来"), with `n_frames_nan` and `record_only_above_first_crossing`, mean over the finite probe frames. They cannot change ℓ0, ℓ_ceil or any gate (Codex C6 confirmed).
- Alternatives: (a) stop the whole level generation — the rule's outcome (ℓ_ceil) is fully determined before these candidates; stopping would block s03 on table entries the plan does not use; (b) do not evaluate above the crossing — loses the table the plan asks to record.
- Flagged to the orchestrator in the s03 report; reverting to (a) is possible before s05.

## S03-7 · 2026-12-02 · s03 session · s03 · Level dry run, then final products from the reviewed code
- Chosen: `s03_50_levels.py --dry-run` (no levels.json/lock) was run during the code review to find stop cases and timing; after all Codex fixes every scene product (split/frames/undist/views/locks, norm, clean conditions, check_data, levels + lock, selftest conditions, negative controls) is regenerated from scratch with the final code, so every recorded script hash is the reviewed one. Development outputs before the regeneration (scene data and logs/data) are moved by `scripts/s03_95_final_pipeline.sh` to `wp2v2/dev_pre_review_20261202/` on tool (rename only, kept, not synced, not used); the local mirror's copies of them are in `remote-mirror/tool/_dev_pre_review_20261202/`.
- Alternatives: keep the early outputs (their generator hashes would not match the reviewed scripts — Codex C5).

## S03-8 · 2026-12-02 · s03 session · s03 · Allowed stacks
- Chosen: a condition has one kind or one of the three plan §7.4 pairs, fr1 only (builder refuses anything else); stacking order stride → blur → exposure → noise → pose → drift; drift and stride never stack in the plan, so their behaviour under stacking is not defined.
- Reason: plan §7.4; Codex C3.

## S03-9 · 2026-12-02 · s03 session · s03 · Implementation details of checks
- D04 is record only (WP1 R1) but must have executed (`executed_ok`); an exception fails D04 (Codex C5).
- Blur M uses `ceil(2·p99)` of the computed p99 (float round-off can push an exact integer up by one, e.g. 20.0000000001 → 21); pixels on the last row/column may project 1e-13 px outside [0, W−1] under zero motion and then keep L(u) (output still bit-identical, test t17).
- Input hash (plan §7.1) canonical form: `sha256(json.dumps({"files": sorted [relpath, sha256], "arm", "seeds": [machine, sampling]}, sort_keys, separators=(",", ":")))`, relpath as written in transforms.json (training rgb/depth, transforms.json, sparse_pc.ply).

## S03-10 · 2026-12-02 · s03 session · s03 · tool can reach va directly; transfer route for later steps
- Fact: on 2026-12-02 ~20:29 the user made `va` reachable from tool (tool `~/.ssh/config` `Host va` → guangdong-b-is.cloud.infini-ai.com:43189, user va); verified by the orchestrator and by this session (`ssh tool 'ssh -o BatchMode=yes va hostname'` → `is-ddbfr7aczqedftb7-devmachine-0`, rc 0). This replaces the s02 assumption "tool cannot resolve va" (S02-19 route), not its gate.
- Chosen: from now on code and data may go tool → va directly (tool-side `rsync`/`tar` to va); the gate stays the same: byte-identical copies, an archive or per-file sha256 comparison on both hosts recorded in a verdict file. s03's own copy used the local relay (`scripts/relay_tool_to_va.sh`, chunked + sha256), started before the direct route existed.
- Why the relay was hardened (facts): from this machine, long transfers to tool and to va stalled repeatedly on 2026-12-02 (a direct tar stream broke and left a partial extraction on va, which the complete extraction then overwrote; unthrottled pulls stalled after ~18 MB; whole-file rsync pushes to va timed out). The rate-limited, chunked, retried relay with sha256 at every hop is what went through.

## O4 · 2026-12-02 · orchestrator · s03 sign-off · Accept S03-6 and note s03 risks
- S03-6 accepted (option A): the probe stop rule applies to the candidates that determine ℓ0 / ℓ_ceil (up to and including the first d̄ > W/4 crossing); candidates above it with no kept points are record-only. Codex C6 confirmed no effect on ℓ0, ℓ_ceil or any gate. Alternative B (literal stop on any candidate) would leave drift_yaw without levels and require a plan revision.
- Risks recorded for later steps (no action now): blur span only r ≈ 1.9 (≈ 25× over 6 levels, ceiling = one source-frame interval; fr3 collapse may be unobserved); noise ℓ5 realized ≈ 88 DN vs 127 requested (clipping ≈ 40 %; x-axis uses realized); fr1 pose_rot ℓ5 = 30° gives d̄ = 281 px over all train frames vs 120 px on probe frames (state in results); fr1 depth D04 worse than fr3 — the s06 clean depth-ratio check (±5 %) may be marginal; if it fails, s06 stops and the orchestrator escalates (gate 3/4 logic), thresholds are not relaxed silently.

## O5 · 2026-12-02 · orchestrator (user request) · Plan revision V1: 4090s never wait for tool
- User: "先开4090的实验，等tool的结果出来的时候再对比跨机器是否可行；如果可行，再把部分实验分配给tool，如果不行，就全部在4090上跑；不要让4090等tool".
- Chosen (EXPERIMENT_PLAN §15 V1): dynamic pull queue with unchanged eligibility constraints; tool tail rule (tool takes a run only if remaining va-eligible work × t_va/2 ≥ t_tool); calibration locked from va refs alone, tool cross-host refs run in parallel and gate tool's participation per scene afterwards; s05 → s06–s10 as one continuous campaign session advancing by frozen rules, stopping only on the listed conditions.
- Alternatives: keep static LPT assignment and per-step sessions (va idles at step ends and waits for tool's slower tail; every step change needs a user message because event-triggered turns cannot start sessions); va only (wastes tool even if cross-host passes).
- Made before any v2 GPU run (only s03 clean data, levels and selftest conditions exist). No criterion, threshold, level or algorithm changed.

## S04-1 · 2026-12-02 · s04 session · s04 · Run ids, attempts and layout
- Chosen: run id = condition name with `_k<k>` always + `_<arm>` (plan §4.2), plus a role suffix for non-result runs: `__xhost` (tool cross-host clean refs, same seeds/inputs as the va refs), `__smoke_tool|__smoke_va` (2000 steps), `__timing_tool|__timing_va`. Each try is an attempt `a<N>`: `outputs/<scene>/runs/<run_id>/a<N>/` (run_meta, status, checkpoints, eval/, sealed/, slim.ckpt, ns/) and `logs/train/<run_id>/a<N>/`. The parser rejects any id that does not round-trip and any joint combination outside the three fr1 pairs.
- Alternatives: pilot-style flat names (no room for attempts/retries and cross-host duplicates of the same seed).
- Made before any training.

## S04-2 · 2026-12-02 · s04 session · s04 · Command whitelist and config check
- Chosen: the ns-train argv must equal `v2_runs.train_argv` exactly: splatfacto + bookkeeping (`--vis tensorboard` for the §3.6 TB records, `--output-dir`, `--experiment-name`, `--timestamp run`), both seeds = k (§3.2), `--pipeline.model.camera-optimizer.mode off|SO3xR3`, smoke only `--max-num-iterations 2000`, then `nerfstudio-data --data <cond>` + exactly the four §2.4 options. The pilot's extra `--depth-unit-scale-factor 0.0002 --downscale-factor 1` are NOT added (plan §3.1 literal; splatfacto trains RGB-only, the evaluator reads GT depth itself, and auto-downscale keeps 640-px images at factor 1 — the evaluator checks the camera size). config.yml is parsed without importing nerfstudio and checked key by key; the full diff against a reference config (the va timing run fr1 clean seed 0 fixed, set in s05) may only contain experiment name, output dir, data path, scene scale, the two seeds and `camera_optimizer.mode` (+ iterations for smoke); so3 vs its fixed partner may differ only in name/output dir/mode, and their input-file records must be identical (pair_input_violations).
- Alternatives: argv-only check (misses defaults changed elsewhere); a reference per scene (two references; scale/data are value-checked anyway).

## S04-3 · 2026-12-02 · s04 session · s04 · Evaluator details
- Chosen: weights from `slim.ckpt` loaded exactly like `eval_setup` (config, datamanager target, `setup(test_mode='val')`, `load_pipeline`); held-out cameras from the dataparser outputs of val and test; GT RGB sha256-checked against split.json; aligned render = in-place pose of a camera copy; our metric→scene convention must reproduce the dataparser camera (≤ 1e-6) for every held-out view; A = I exactly ⇒ one render set (`aligned_is_unaligned`). Representative views saved for the primary score only. Test: metrics, renders, checks, diagnostics, warnings/stdout/stderr, wall time and memory of the test phase only in `sealed/` (11 files, hashed from the in-memory bytes); unsealed record = one boolean + hashes; val-phase memory/time snapshotted before the test phase (Codex K3). LPIPS weight-file sha256 recorded per run (compared across hosts in s05).
- Not testable offline (no gsplat in s04): real export via `collect_camera_poses`, pose_adjustment cross-check, slim load, rendering, metrics on renders — listed as s05 runbook checks 3.4–3.7.

## S04-4 · 2026-12-02 · s04 session · s04 · Scoring/report choices
- Chosen: clean refs in reports are scored leave-one-out (q_LOO, never in level votes); ΔSSIM/ΔPSNR/ΔLPIPS and (b) use the clean means of the SAME split (test: the clean refs' test metrics), global thresholds always from the val calibration; the exploratory relative poor column on test only; q_low only from val_frozen.json; the scores file is verified (thresholds = calibration, classes/poor both ways, q_low = val_frozen, complete run set, final attempts, rescoring from the metric tables) before tables are written.
- Reason: plan §6.2, §6.5, §6.6, R23; Codex K5.

## S04-5 · 2026-12-02 · s04 session · s04 · Queue semantics
- Chosen: one runner per host (host lock), one worker per slot (slot lock = the wrapper's flock); lifetime limit of 2 counted attempts per run (excluded attempts do not count); a check failure is never retried, also after a restart (status.json); tool OOM of a study run → `retry_va_<step>.json` → push → `build/run --retry-va` on va; xhost/smoke/timing runs retry on tool (moving them would change what they measure); the identical-input skip applies to main-role runs only (xhost refs duplicate the va inputs by design); failures per host `failures_<host>.csv`, union for the lock; pair re-run (§8.5) via `s04_70_queue.py pair-rerun` on va: both members' attempts excluded, one serialized queue (fixed then so3 on va_gpu6). Condition locks live in `outputs/queue/locks/` (data/ untouched).
- Reason: plan §8.1, §8.5, S02-18; Codex K7.

## S04-6 · 2026-12-02 · s04 session · s04 · Scoring hub and record transfer
- Chosen: va is the scoring hub (calibration refs, all so3 runs); tool pushes its run records with `s04_72_push_results.sh` (sealed/, ns/, checkpoints excluded; immutable files never overwritten; tool-only mutable files — retry lists, failures_tool.csv — overwritten; sha256 verdict). `outputs/test_opened/` copies only after test_opened.json exists on va.

## S04-7 · 2026-12-02 · s04 session · s04 · Freeze and lock
- Chosen: `lock_manifest.py freeze-val` and `lock` both require run lists for s06–s10 (a step cut by the orchestrator under plan §9 gets a run list with `"runs": []` and a `"cut"` reason) and a final ok attempt or failures row for every planned run; val_frozen.json stores the exact run set (id, final attempt, status, planned) with its sha256, explicit q_low cells, levels, onset/collapse, (b), interaction; the snapshot tables go to `report_val_frozen/`; lock refuses if the run set or those tables changed; `created_ns` < `time_ns` strictly; test_opened.json created with O_EXCL.

## S04-8 · 2026-12-02 · s04 session · s04 · Sealed-read scan limits
- Chosen: `s04_80_scan_sealed.py` is line-based (comments/docstrings ignored) with an explicit allow list per file and a generic-traversal rule (os.walk/listdir/glob/find/du only via `walk_unsealed` or on a reasoned allow list). It is a supporting check next to the structural rules (sealed/ written only by the evaluator, read only through `read_sealed_bytes` after test_opened, excluded from sync and push). Files under `scripts/tests/` are allowed (synthetic temp fixtures); Codex K8 judged this acceptable for this code base.

## S04-9 · 2026-12-02 · s04 session · s04 · so3 smoke run on tool
- Chosen: plan §9 asks for one `fixed` + one `so3` smoke run per host; the tool so3 smoke run (`fr1_clean_k0_so3__smoke_tool`, 2000 steps) is an exception to "all so3 runs on va" because it is not a result run (role smoke).

## S04-10 · 2026-12-02 · s04 session · s04 · Timing and footprint for the gates
- Chosen: `docs/timing.json` per_run_s = total stage wall time of the timing runs (pre + train + slim + eval + post; tool so3 = tool fixed, tool never runs so3 study runs); footprint per run = largest run+log dir of the timing runs + the largest of the fr1 blur/noise ceiling conditions of the s05 determinism set (data/fr1_desk/selftest_xhost). Sizes are taken with `walk_unsealed`.

## S04-11 · 2026-12-02 · s04 session · s04 · s06 assignment observation (no change)
- Fact (dry run, both hosts): with equal assumed times the frozen §8.1 rule puts all 10 va `fixed` clean refs on va_gpu6 and all 10 `so3` refs on va_gpu7 (alternating ties). Both are RTX 4090; no rule is changed. After s05 the measured times may reorder the assignment.

## S04-12 · 2026-12-02 · s04 session · s04 · Campaign state and claims (plan revision V1, O5)
- Chosen: the global todo/claim/done state lives on va (`outputs/campaign/state.json`, changed only under the flock `outputs/campaign/.state.lock`); va's two slot workers claim locally, tool claims and reports over `ssh va` (`s04_71_campaign.py claim/complete`), because va cannot reach tool; every claim (slot, host, stage, ns time, tail-rule numbers) is appended to `outputs/queue/queue_campaign.json`. Claim order (stage, run_id); va_gpu6 is polled before va_gpu7. Tool pushes its run records to va after every run (s04_72) before reporting, so the feeder on va sees them.
- Alternatives: state on tool (va cannot reach it); per-host lists merged later (no global priority, races between hosts).
- Made before any GPU run.

## S04-13 · 2026-12-02 · s04 session · s04 · Tool tail rule details
- Chosen: rule applied to every run va could also run; tool-only runs (`__xhost` cross-host refs) are exempt (otherwise the cross-host check could be blocked). n = va-eligible todo runs left after the claim; t_va = mean of va fixed and va so3 timing runs, t_tool = tool fixed timing run (docs/timing.json; plan §9 assumptions 360 s / 600 s before s05); allowed iff n · t_va / 2 ≥ t_tool (boundary allowed; unit test t29).

## S04-14 · 2026-12-02 · s04 session · s04 · Feeder rules (V1 item 4)
- Chosen: calibration when all 20 va clean refs are final: any without a successful attempt → stop (plan §8.5 "must be completed"); check-clean over all successful clean refs present (incl. tool refs already pushed) fails → stop; else calibrate → 192 coarse runs. Cross-host per scene once calibration is locked and the 5 `__xhost` refs are final: all successful + clean checks pass → §8.2 crosshost verdict; a missing/failed tool ref → FAIL (scene va-only). so3 pair enqueued when its fixed coarse partner has a successful attempt (partner failed → pair not run, plan §7.3). Densify for a (scene, kind) when its 12 coarse runs are final (ok / failed / skipped) via `plan_densify.py --kind` (per-kind plan files `outputs/<scene>/densify/`). Joint when the fr1 coarse runs of pose_rot, pose_trans, blur, exposure, noise are final. A run sent back after a tool OOM keeps its stage and becomes va-only. A feeder exception stops the campaign.

## S04-15 · 2026-12-02 · s04 session · s04 · Condition bytes for tool when determinism is not IDENTICAL
- Chosen (plan §8.2 / S02-17 "only va generates, tool uses copies with sha256 check"): tool asks va (`s04_71_campaign.py make`) to build + check the condition, copies it with rsync into a temp dir, verifies every file against the manifest's sha256, renames it into place, and records va's check result as its own check record marked `copied_from_va`. With IDENTICAL determinism, tool builds locally as before.

## S04-16 · 2026-12-02 · s04 session · s04 · Start gate in campaign mode
- Chosen: plan §8.4's start gate per driver with an upper bound of the runs the host can take in the whole campaign: va 428 (all study runs), tool 226 (10 cross-host refs + 96 unpaired coarse runs of blur/exposure/noise/stride + ≤ 96 densify + 24 joint); running gate (< 30 GB) per run unchanged.

## S04-17 · 2026-12-02 · s04 session · s04 · Static queue kept for s05 only
- Chosen: s05 (smoke + timing; every run pinned to its host by its role) keeps `s04_70_queue.py`; `run` refuses s06–s10 (superseded by the campaign, V1); `dry-run --step s06` is kept as a reference. S04-11's static s06 assignment no longer applies.

## S04-18 · 2026-12-02 · s04 session · s04 · Pair re-run inside the campaign
- Chosen: `s04_71_campaign.py pair-rerun --run <so3>` (va, only while no va driver holds the host lock): both members' attempts excluded, the fixed member back in the todo list, the so3 member re-fed by the normal rule after the fixed member succeeds again (serialization by dependency instead of one slot).

## O6 · 2026-12-02 · orchestrator · Unattended overnight campaign: execution choices
- Context: user going to sleep (23:4x), asked to start the s05+campaign session now so it runs as soon as s04 is done.
- Cut gate (§9 / V1 item 5 "projected > 34 h"): does **not** stop the campaign. Queue priority already runs clean > coarse > densify/so3 > joint, so any cut (PLAN §10 order) can still be decided in the morning without wasting runs; the session records the projection and continues. Reason: user said one-day completion is only a wish, quality first; stopping would idle the GPUs overnight.
- Clean check failure (§8.3) for one scene/arm: stop claiming runs of that (scene, arm) and everything that depends on it, keep running the other scene, report. No threshold is changed. (Plan says "停下报告"; this narrows the stop to the affected scene, criteria unchanged.)
- s04 hand-off: the campaign session waits for `refine-logs/orchestration/s04_FINAL`; then up to 45 min for orchestrator `s05_GO` / `s05_STOP`; with neither, it runs its own s04 gate check (all report rows PASS, latest K7/K9 re-reviews PASS, offline tests + negatives PASS on both hosts with final code, scripts identical on both hosts) and proceeds only if all hold.

## S04-19 · 2026-12-03 · s04 session · s04 · Campaign robustness (Codex K7 re5–re10, K9 re4–re8)
- Chosen: `init` requires s05 to have passed (s05_gate: 7 smoke/timing runs successful on va after tool's push, docs/timing.json, reference config, va JIT records, determinism verdict copied to va); one va dispatcher (offer order va_gpu6, va_gpu7 each tick); driver restart returns its own dangling claims to the todo list (an attempt without status.json then counts as a check failure → stop, plan §8.5); completion idempotent (also retry_va replays in any later state); an earlier tool OOM of a recovered study run goes straight to va; stall rule: a claim older than max(4 × t_host, 1 h) or tool-only cross-host refs pending with no tool claim for 2 h → stop with the reason; feeder restart-safe (existing calibration lock, crosshost file, densify plans, joint axes reused; run lists before the state commit); every feeder advance writes its inputs (sha256 of the input runs' val metrics or input hashes, artifact sha256) and outputs to decisions.jsonl and a line to outputs/campaign/progress.txt (mirrored to refine-logs/orchestration/s06_campaign_progress.md by the executor); only the va host-lock owner writes `DRIVER_EXIT_va.json` (a refused contender writes `DRIVER_REFUSED_va_<ns>.json`).
- Tests: whole-campaign dry run with an independent per-claim oracle, exact counts (422 runs, 80 densify on the synthetic metrics), recomputed audit hashes, PASS and FAIL cross-host, stop conditions, real flock contention, the real dispatcher tick and exit records.

## S05-1 · 2026-12-03 · s05+campaign session · s05 · s05 executed as written; measured budget recorded
- Facts: every runbook §0–§5 criterion passed with the s04 code unchanged (no S05 code fix). Cross-host determinism IDENTICAL (2542 files) → tool builds its conditions locally (S04-15 not used). Measured per run (docs/timing.json): va fixed 512.0 s, va so3 621.4 s, tool fixed 537.8 s (plan §9 assumed 360 s / 600 s) → 438 runs ≈ 22.6 h idealized on 3 slots, 33.7 h va-only; cut gate (> 34 h) not reached, so `init` needs no `--cut-decision`. Reference config = va timing fixed run (S04-2).
- Risk noted (no action): so3 clean timing run aligned RGB shift median 2.12 px vs the §8.3 gate 3 px (fixed 0.69 px); fr1 depth ratio 0.973 / 0.980 vs [0.95, 1.05].

## O7 · 2026-12-03 ~01:1x · orchestrator · tool start gate (campaign session question)
- Situation: s05 PASS, campaign running on va since 01:04 CET; tool driver refused by its start gate (free 137.0 GB < 198.5 GB = S04-16 whole-campaign bound 226 runs × 0.497 GB × 1.5 + 30). If tool never claims, the stall rule would stop the whole campaign ≈ 03:04 because tool's 10 cross-host refs stay pending.
- Chosen: A — plan-literal §8.4 start gate per stage (tool-eligible runs of the current stage, re-checked at each new stage; S05-1b), running gate (< 30 GB) unchanged; plus a guard: a stall caused only by tool-only pending runs never stops va — tool is marked out for that scene/stage (va-only, reason recorded). Codex targeted re-review, offline tests, sha256-verified code copy; va drivers not interrupted. Fallback B if A is not small.
- Alternatives: B (tool out entirely, va-only ≈ 33.7 h; loses tool's ≈ 1/4 extra throughput and the cross-host evidence); keep S04-16 bound (never satisfiable on tool with 137 GB free).
- Not a plan revision: §8.4 text is restored; S04-16 was stricter than the plan. Made after va clean runs started but before any result was read for decisions; no criterion depends on it.

## S05-1b · 2026-12-03 · s05+campaign session (orchestrator O7) · campaign · Tool start gate per stage; tool unavailability never stops va
- Fact: the tool driver was refused by its start gate (free 137.0 GB < 198.5 GB: S04-16 bound of 226 runs × 0.497 GB × 1.5 + 30). Plan §8.4 says "runs assigned to this host in this step".
- Chosen (orchestrator decision O7, option A + guard): tool's start gate is checked on va inside `claim` once per stage, before tool's first claim from it, with n = tool-eligible todo runs of that stage (`state.tool_gate`); a refusal marks tool out for that stage only. Tool unavailability — stage gate refusal, running gate or STOP_tool before an attempt (outcome `tool_out`: the run returns to the todo list va-only), driver exit (`tool-out` rpc, carrying any undelivered completion), 1.5 h silence with tool-only runs pending, a tool-only claim older than 0.75 × its lease (`tool-watch` on va every 60 s) — marks tool out and moves pending tool-only `__xhost` runs to `skip` (their scene's cross-host verdict becomes FAIL = va-only, plan §8.2), written to decisions.jsonl (`campaign_tool_out`) and progress.txt; va continues. A stall of va-eligible work still stops the campaign; a pushed check failure of a dead tool-only claim still stops it (plan §8.5). The earlier tool-only thresholds (5400 s, 0.75 lease) act before the s04 rules (7200 s, 1.0 lease) of the va driver that keeps running the s04 code in memory (not restarted, O7); they only ever mark tool out.
- Alternatives: B (tool out entirely, scenes va-only ≈ 33.7 h); keep S04-16 (tool never runs; stall rule would stop the whole campaign 2 h after init).
- Also: t24 (s04 test) built a real unplanned condition `fr1_noise_0p5dn_k9` in tool `data/` once the s05 determinism verdict was IDENTICAL; moved to `logs/env/s05_stray_t24/` (not in any run list), test made verdict-independent.
- Codex K7 S05-1b: FAIL → re1 FAIL → re2 FAIL → re3 FAIL → re4 PASS (`refine-logs/code_review_K7_S05-1b.md`). Made after the first s06 va runs had started (no scoring or threshold affected; only scheduling code).

## S05-2 · 2026-12-03 02:15 CET · s05+campaign session · campaign · Fallback B: tool removed, both scenes va-only (O7 fallback)
- Facts: after S05-1b tool ran `fr1_clean_k0_fixed__xhost` (status ok, train 525.7 s, 02:00:35) but its record push to va (`s04_72_push_results.sh`) ran at ≈ 17–24 KB/s (measured: 2 MB scp tool→va 98 s, local→va 126 s; at 01:01 the same link moved ≈ 1.2 MB/s) and re-sends every tool record each time (105 files, 37.6 MB, growing by ≈ 13 MB per run; va only skips existing files on extraction). Projection: first push ≈ 40 min, the next ones longer → the xhost claim would pass 0.75 × lease (02:36, tool-watch) and 1.0 × lease (02:51, the s04 rule in the running va driver = whole-campaign stop), with a half-extracted attempt dir on va (no status.json = check failure under the S05-1b rule); a push failure over this link also maps to a campaign stop (s04 rule).
- Chosen: O7's fallback B. `touch tool:outputs/queue/STOP_tool`; on va `s04_71_campaign.py tool-out --run fr1_clean_k0_fixed__xhost --slot tool_gpu0 --outcome tool_out --detail "…"` (applied with the normal complete: xhost → skip, receipt) → `tool_out` (all), the other 9 xhost refs → skip. Both scenes' cross-host verdicts will be FAIL by absence = va-only (plan §8.2 handling; the criterion itself was never evaluated — reported as "not run: tool link too slow", not as a cross-host failure of the data). va was not touched.
- Alternatives: fix the push to send only missing files + push timeout/self-limit (more code + review while the race ran; tool would still add only ≈ 1 run / 17–25 min at this bandwidth); keep tool on xhost only (≤ 2 refs before tool-watch drops it; push-failure stop risk).
- Effect: va-only projection 33.7 h idealized (docs/timing.json) — below the 34 h cut gate but close; O6: not a stop.

## S05-3 · 2026-12-03 03:49 CET · s05+campaign session · campaign · Condition pre-generation on va CPU (plan §8.1 "batch pre-generation")
- Fact: in the coarse grid each new condition is built and checked inside the run's make stage while the GPU waits (fr1 blur: build ≈ 108–124 s + check ≈ 119 s ≈ 4 min per level, both slots idle when they wait on the same deterministic condition; training ≈ 10.5 min) → ≈ 25–30 % GPU idle.
- Chosen: `va:wp2v2/tools_s05/prefetch_conditions.py` (copy: `refine-logs/orchestration/s05_3_prefetch_conditions.py`, sha256 2a3a5d29…), tmux `prefetch` on va, CUDA hidden: one at a time, for the next 6 distinct conditions of the campaign todo list in claim order, calls ONLY the frozen `v2_queue.make_condition(spec, "va", log)` (same per-condition lock, build script, condition check and record as the make stage); the run's make stage then finds "condition present and checked". Exits when the campaign stops/ends. Plan §8.1 explicitly allows batch pre-generation; no frozen value, rule, script under `scripts/` or record format changes; va has 112 cores / 770 GB free RAM.
- Alternatives: leave as is (≈ +25 % wall); change the driver to prefetch (code change + review, va driver restart).

## O8 · 2026-12-03 ~06:5x · orchestrator (user decision) · Bring tool back; no cuts
- User: "拉回 tool，先不砍".
- Situation: tool left the campaign at 02:15 (S05-2 fallback B) because tool→va pushed ≈ 37.6 MB per run at ≈ 20 KB/s; va (shared host) slowed to 11–17 min/run; 05:19 projection ≈ 36 h total.
- Chosen: tool re-enters via small-push mode (status, run_meta, per-view val metrics, sealed metrics as opaque bytes, check results; big files stay on tool with a sha256 manifest), runs the 9 remaining cross-host refs, then the real §8.2 verdict per scene decides whether tool takes unpaired runs; tool-out guard kept (30 min push stall). Code change gets Codex re-review, tests both hosts, sha256-verified copy. No cuts (O6 stays).
- Not a plan revision: tool never feeds calibration (locked before); eligibility, criteria and §8.2 unchanged.

## S05-4 · 2026-12-03 · s05+campaign session (orchestrator O8, user: "拉回 tool，先不砍") · campaign · Tool back: small pushes, re-entry via plan §8.2, wider tool-out guard
- Chosen: (1) tool pushes per run only the files va reads (`v2_campaign.small_push_selection`: status.json, run_meta.json, checkpoints.json, eval/val_metrics.json, eval/eval_record.json, eval/trajectory.csv, the small stage logs, the tool condition-check record + its report, failures_tool.csv; ≈ 40 KB tar in the test) to `va:.incoming/<run>_<ns>/` with a sha256 list; va's `accept-push` places them under the state lock only while tool holds the claim (validated paths, no symlinks/unlisted files, full plan first, attempt dirs renamed whole, immutable files never overwritten); big files (slim.ckpt, eval/views, poses.npz, train.log, wrapper.log, vram.csv) stay on tool with `logs/env/bigfiles/<run>.sha256`; push bounded by one 30-min deadline. (2) `tool-reenter` (va): skipped `__xhost` refs back to todo (fr1 k0 reused as done 'ok': its successful attempt is already on va, pushed IDENTICAL 105 files at 02:29), cross-host verdicts of both scenes reset to "not evaluated", tool_out cleared, stage gates re-checked, heartbeat set; the running va feeder then evaluates §8.2 with the locked calibration when a scene's 5 refs are final (PASS → tool joins that scene's unpaired runs; FAIL → va-only). Tool runs never feed calibration (locked 10:00:08 CST). (3) Guard: a failed/stalled push returns the run to va (outcome tool_out) and ends tool; tool-watch now treats ANY tool claim older than 0.75 × lease as a tool stall (tool out; a main run back to va va-only, or done 'ok' if its successful attempt was already pushed; a pushed check failure still stops); va claims beyond lease still stop.
- Deviation from O8 wording: the sealed test-metrics file is NOT pushed. Project rule: sealed/ is not opened, read or synced before the manifest lock; the s11 design already handles tool runs: `open_test.py` runs on each host for its own runs and only the opened copies are pushed (`s04_72_push_results.sh --with-opened-test`). Its sha256 is in the pushed eval_record.json (what lock_manifest needs).
- Codex K7 S05-4: FAIL → re1 FAIL → re2 PASS (`refine-logs/code_review_K7_S05-4.md`). Scheduling/record transport only; no criterion, threshold, level, seed or training setting changed.

## O9 · 2026-12-03 ~07:5x · orchestrator · Record-completeness check failure (fr1_drift_yaw_2p82degpm_k1_fixed a1)
- Situation: campaign stopped 07:47 CET; only failed check `tb_train_total_present` (final "Train Total (time)" TB scalar not flushed); training reached step 29999, exit 0, eval checks all true, val metrics finite; 1 of 57 runs.
- Chosen: A — rerun as attempt 2 with same seed/inputs on va, a1 excluded with reason (files kept), stop cleared by audited state edit, drivers restarted. Standing rule: failures consisting only of record-completeness items (pipeline exit 0, last step reached, all eval/config/seed/input-hash/data checks true) are retried once automatically; a second identical failure stops. Implemented with Codex re-review + tests.
- Alternatives: B accept a1 with train time from stages.tsv (an exception to the §3.6 record check); C stay stopped (idles GPUs).
- Not a plan revision: no criterion or threshold changes; same-seed retry is already the §8.5 rule.

## S05-5 · 2026-12-03 · s05+campaign session (orchestrator O9) · campaign · Record-completeness-only check failures: one automatic retry; resume command
- Fact: fr1_drift_yaw_2p82degpm_k1_fixed a1 failed only `tb_train_total_present` (nerfstudio's final TB scalar 'Train Total (time)' at step 30000 not flushed before exit; training reached step 29999, pipeline exit 0, eval ok) → campaign stop 14:47:10 CST. O9: re-run as attempt 2 by hand (done 08:11 CET: a1 excluded, files kept; audited state edit), and a standing rule.
- Chosen (rule): `v2_queue.record_only_failure` = ok false, category check, pipeline exit 0, failed_checks non-empty and ⊆ {tb_train_total_present, tb_camera_opt_stats_present} (TB scalars at the final step; every other post/eval/config/seed/input-hash/data check passed, since failed_checks lists every false check). Such an attempt is excluded (global list + per-attempt marker, reason tagged "record-completeness") and the run is retried once with the next attempt number, same seed/inputs, no stop; a second such failure, or any other check failure, stops as before. Also after a crash between status and exclusion (restart path). `s04_71_campaign.py resume --reason --decision [--rerun RUN]` lifts a stop (kept in state.resumes) only while no va driver runs; --rerun only for a record-only failure whose retry is unused.
- Codex K7 S05-5: FAIL → re1 PASS (`refine-logs/code_review_K7_S05-5.md`). Deployed by a planned drain (stop 15:31:54 CST) because process_run runs inside the driver processes.

## O10 · 2026-12-03 ~08:4x · orchestrator · Deployment race during the O9 rerun (a2)
- Situation: a2 of fr1_drift_yaw_2p82degpm_k1_fixed trained and evaluated fine but its drop_full stage imported a half-written `v2_common.py` while the S05-5 code copy was extracting on va → `slim_present_full_deleted` failed; the cause is the deployment, not the run.
- Chosen: A — exclude a2 (reason "deployment race", files kept), rerun as a3 with same seed/inputs; code copies only while drained, enforced by the copy script (refuses with active runs) and by a pre-claim scripts-hash check in the drivers; audit any other run that imported code during the copy window.
- Alternative: B treat the repeat as missing (level judged with one repeat) — loses data for a cause unrelated to the condition.

## S05-6 · 2026-12-03 · s05+campaign session (orchestrator O10) · campaign · Code copies only while drained (enforced); a2 excluded as deployment race
- Fact: the O9 re-run a2 of fr1_drift_yaw_2p82degpm_k1_fixed trained and evaluated fine, but its drop_full stage imported a half-written `v2_common.py` while my S05-5 code copy (s04_78, tar into va:scripts/) ran (15:31 CST) → `slim_present_full_deleted` false. Audit of all three campaign copy windows (W1 S05-1b, W2 S05-4, W3 S05-5): only a2 affected (s05_progress.md 09:00 entry).
- Chosen (O10): a2 excluded (reason "deployment race (code copy during an active run, S05-6)", files kept), re-run as a3 (same seed/inputs). Operational rule: code is copied to va only while the campaign is drained (stop set, no claims, no driver/slot locks held, no script process running) — enforced in s04_78 (refuses otherwise) and in the drivers (before each claim the scripts sha256 list must equal the deployed list written by s04_78 on both hosts; mismatch → va: stop, tool: tool out). Implementation, Codex review and deployment at the next planned drain (copies are only allowed while drained).
- S05-6 implementation (Codex K7 S05-6: FAIL → re1 FAIL → re2 WARN → re3 PASS, `refine-logs/code_review_K7_S05-6.md`): deployment barrier `<ws>/.deploy.lock` (copy exclusive on both hosts for check + extract + list + record, va part in one ssh session; drivers, tool-watch, the prefetch helper and every run_cpu.sh job hold it shared from before importing code; drivers launched as `flock -s .deploy.lock bash scripts/run_cpu.sh …`); `s04_79_drained_check.sh` (host/slot locks, all processes of the user working in the workspace, campaign stopped/ended without claims); `logs/env/code_deployed.json` on both hosts written only when the host's listing equals tool's; va claims through `guarded_claim` (mismatch → campaign stop), tool checks before each claim (mismatch → tool leaves → tool out); unsafe file names refused. run_cpu.sh (part A) changed on purpose: the s04_05 guard's part-A hash lines change accordingly.

## O11 · 2026-12-03 ~09:3x · orchestrator (user request) · Read-only diagnosis of va slowness
- User: "查吧，但是别停任何进程，别把别人的实验kill掉了".
- Campaign session asked for a read-only diagnosis (no stopping, killing, renicing or signalling any process; no drivers drained; no system changes) → `orchestration/s05_va_slowness.md`; any fix is proposed only and decided by the orchestrator/user afterwards.

## O12 · 2026-12-03 ~09:5x · orchestrator · Shorten drains; transient ssh errors are retried
- Facts (va state.json 16:30 CST): done 72, todo 189 (+ later feeds), va drained since 16:30 CST for S05-6; fr1 cross-host PASS 16:12 CST; tool out 16:23 CST on one ssh `kex_exchange_identification` error during the fr3 k0 xhost push → fr3 cross-host recorded FAIL by absence.
- Chosen: restart va immediately after S05-6 (or on current verified code if S05-6 needs > ~20 min more); ssh/connect errors in pushes retried with backoff before tool-out; re-admit tool for fr1; rerun fr3 xhost refs for a real §8.2 verdict.

## S05-7 · 2026-12-03 · s05+campaign session · campaign · Push retries within the 30-min deadline (O8 as written); tool re-entered for fr3
- Fact: after S05-4, tool ran all 5 fr1 cross-host refs → feeder §8.2 with the locked calibration: **fr1 PASS** (16:12:51 CST, `outputs/crosshost_fr1.json`) → tool joins fr1's unpaired runs. Then one transient ssh failure (`kex_exchange_identification: Connection closed`) during the push of fr3_clean_k0_fixed__xhost made push_small fail → tool_out → tool out, the other fr3 refs dropped → fr3 cross-host FAIL by absence (16:23:47). O8 says tool is out only when no push completes within 30 min, so my S05-4 implementation was stricter than the decision.
- Chosen: push_small retries ssh transport failures (exit 255 / kex / connection closed/reset/timed out / timeout) with a fresh stage every ≤ 60 s until the 30-min deadline; a refusal by va stays final. Codex K7 S05-7 PASS. Deployed with S05-6 in the same drain (copy IDENTICAL 52 files, list sha256 37a05a74…, deployed record on both hosts; tests tool B 37/37 A 24/24 negctl 18/18 scan 0, va B 37/37 A 24/24 negctl 17/17 scan 0). `resume` (decision O10/O8) then `tool-reenter` (fr3 only: 5 refs back, fr3 verdict reset; fr1's real PASS kept) at 16:48 CST; drivers restarted under `flock -s .deploy.lock`.

## O13 · 2026-12-03 ~10:0x · orchestrator (user request) · Stable tool participation
- User: "改一下tool参与的那个规则吧，让tool稳定参与".
- Chosen (replaces the tool-out triggers of O8/O12): push failures affect only the run, never tool as a whole; tool marked out only if unreachable > 2 h, disk running gate, or 3 consecutive training/check failures, with automatic re-admission; async push queue on tool with indefinite backoff retries; dependency guard — a tool push blocking a va-needed feed for > 30 min triggers a same-seed rerun on va, first passing attempt used, the other an excluded duplicate; fastest measured push route with automatic fallback. Eligibility, §8.2 and the tail rule unchanged; fr3 xhost refs rerun for a real verdict.
- Not a plan revision: criteria, calibration and pairing unchanged; duplicates are same-seed reruns as in §8.5.

## O14 · 2026-12-03 ~10:2x · orchestrator · va slowness (O11 report `orchestration/s05_va_slowness.md`)
- Findings: GPU step time unchanged (8.3–8.5 ms); extra 4–7 ms/step in a CPU-bound single-thread Python loop + logging on the network FS; slow periods coincide with host load 14–75; no OMP/MKL limits (122 threads). Not our prefetcher, data loading, clocks or throttling.
- Chosen: env-only thread limits (OMP/MKL/OPENBLAS = 8) for later runs after an A/B on one va pair, kept only if faster or neutral, recorded per run; nerfstudio output/TB on node-local disk during training (paths only) if such a disk exists, with Codex re-review + test. Bundled into the O13 deploy drain. Cost numbers will carry a host-load caveat.
- Rejected: CPU pinning (cannot see other tenants' cores), fewer evals/logs (config change → plan revision).

## S05-8 · 2026-12-03 · s05+campaign session (orchestrator O13, user: "改一下tool参与的那个规则吧，让tool稳定参与") · campaign · Tool participates stably: async pushes, va duplicates, tool-out only for unreachable/disk/failures
- Facts: cross-host §8.2 with the locked calibration (real tool refs): **fr1 PASS** (16:12:51 CST; tool mean val PSNR 22.37, ≥ 4/5 stable) and **fr3 PASS** (17:31:47 CST; 23.33) — `outputs/crosshost_fr{1,3}.json`, calibration sha256 8fcd717c…; tool takes unpaired runs of both scenes. Push routes (150 KB): tool→va direct 26.3 s, relay tool→local→va 2.1 + 27.7 s, va→tool impossible → direct only (route logged per push).
- Chosen (replaces the tool-out parts of O8/O12/S05-4/S05-7): see `refine-logs/code_review_K7_S05-8.md` "Final design". No criterion, threshold, level, seed, eligibility rule or tail rule changed; tool runs never feed calibration.
- Codex K7 S05-8: FAIL → re1 FAIL → re2 FAIL → re3 WARN → re4 WARN → re5 FAIL → re6 FAIL → re7 FAIL → re8 WARN → re9 PASS. Deployed in a planned drain (stop 18:40:03 CST).

## O14 · 2026-12-03 · orchestrator (on the O11 findings) · va speed: thread limit A/B and node-local nerfstudio output
- (2) OMP/MKL/OPENBLAS_NUM_THREADS = 8 for runs started after the deploy, first as a concurrent A/B on va (one slot limited, one not), kept only if faster or neutral; env recorded per run. (4) nerfstudio output tree on node-local disk during training, moved back before later stages (paths only). Not (3) pinning, not (5) config changes. Environment/paths only: no training setting, criterion or threshold changes. Results limitation: va run wall-times depend on host load; cost numbers are reported per host with that caveat.

## S05-9 · 2026-12-03 · s05+campaign session (O14) · campaign · Implementation of O14
- Per-slot policy `outputs/campaign/run_env_<host>.json` read at every run start (no drain needed to change it): {"<slot>": {"thread_limit": int|null, "local_ns_dir": abs dir|null}}; wrapper exports/unsets the three thread variables from V2_THREAD_LIMIT; with V2_LOCAL_NS_DIR, `<run dir>/ns` is a symlink to `<local>/<run>/a<N>` during training and is restored by `s04_11_ns_local.sh` (temp copy, diff -r, atomic rename) in its own stage `ns_restore` right after training; run_meta.json env records OMP/MKL/OPENBLAS/V2_* per run. nerfstudio builds its paths without resolve(), so config.yml keeps `<run dir>/ns`. Codex K7 S05-9: FAIL → re1 FAIL → re2 FAIL → re3 PASS (`refine-logs/code_review_K7_S05-9.md`). Deploy drain requested 12:29 CET (stop 19:29:25 CST). A per-slot staggered deploy is not possible under S05-6 (a copy needs both hosts fully drained).
- S05-9 A/B result (13:50 CET, O14 rule "keep if faster or neutral"): two concurrent va pairs, same kind/level, limit 8 on va_gpu6 vs none on va_gpu7 (both node-local output): fr1_pose_rot_0p107deg k0/k1 train 530.0 s vs 528.8 s (neutral); fr1_pose_rot_0p439deg k0/k1 425.5 s vs 442.2 s (limit 3.8 % faster); val PSNR/SSIM within each pair differ by ≤ 0.07 dB / 0.001 (k0 vs k1 noise draws). → limit kept and enabled on both va slots from 13:50 CET (`outputs/campaign/run_env_va.json`; A/B file kept as `logs/env/run_env_va_ab_20261203_1314CET.json`). tool unchanged (not part of the A/B; no policy file). Every run's run_meta.json env says which setting it ran with.

## O15 · 2026-12-03 ~19:4x CET · orchestrator (user: "先不改吧，但是把这个事情记下来") · Criterion (a) is very sensitive for pose kinds — recorded, not changed
- Observation (validation only, read-only recompute from `va:~/vamr/wp2v2/outputs/fr1/runs/*/a1/eval/val_metrics.json`): fr1 `pose_rot` and `pose_trans` get verdicts [mixed, degraded…] already at the smallest levels, so densify case B1 ("onset at or below the smallest level") applies, while mean val SSIM equals clean. Clean refs ×5: mean SSIM 0.7828–0.7844, LOO retention q 0.778/0.806/0.778/0.861/0.778 (q_min 0.778). pose_trans 0.0221 cm: SSIM 0.7833/0.7828, q 0.806/0.733; 0.0947 cm k0: SSIM 0.7832, q 0.722 (aligned) / 0.711, k1 q 0.683 → degraded. pose_rot 0.0263°: SSIM 0.7831, q 0.756/0.839 → mixed; 0.107° k0: SSIM 0.7814, q 0.583 → degraded. My q agrees with the scoring script.
- Diagnosis: not a bug. Criterion (a) (runbook as written) asks each view's SSIM to stay ≥ the lowest of 4 clean refs; the 5 clean refs have identical inputs and differ only by seed, so the band is tight. Any change of the training poses — even < 1 mm, below the TUM ground-truth error — re-shuffles per-view SSIM and puts 25–30 % of the views below the band. For pose kinds (a) therefore measures "a detectable change of the input", not "a loss of quality". Image kinds (noise, exposure) do not show this at their smallest level (to be confirmed with a fixed script in s11).
- Chosen (user): **no change** to criterion (a), its calibration, the densify rule or anything else; the campaign continues as frozen. In s11 (results) and s14 (docs): report (a), (b), (c) and mean ΔSSIM/ΔPSNR side by side; describe (a)'s onset for pose kinds as "onset of a detectable change"; take quality loss from (b) (= the pilot's PSNR −1 dB tolerance definition, fr3 rot ℓ_tol ≈ 0.25° in the pilot); state the limitation that densify points were set by (a) only, so (b) for pose kinds is interpolated between the 6 coarse levels. s11 must also compute q for the smallest image-kind levels to show whether only pose kinds behave this way, and s13 audit must see this entry.
- Rejected: changing (a) now (post-hoc revision after seeing data; would need a plan revision flagged in the results and would be caught by the audit).

## O16 · 2026-12-04 ~07:0x CET · orchestrator (unattended) · tool NVIDIA userspace upgraded by unattended-upgrade mid-run → campaign stop
- Fact (campaign session, `orchestration/s05_progress.md` 2026-12-04 06:51 CET): between 06:49:39 and 06:51:01 CET `unattended-upgrade` on tool upgraded the NVIDIA userspace libs 580.178.04 → 580.196.07 (kernel module still 580.178.04; `nvidia-smi`: Driver/library version mismatch). fr3_pose_trans_0p0372cm_k2_fixed on tool_gpu0: a1 training ok (528 s), eval failed at CUDA init (Error 804); a2 pre stage failed on NVML → check failure in a2 → plan §8.5 stop. Every other tool run finished by 06:40:55 CET, before the upgrade. va clean, drained; 359 done, 47 todo (joint 24, so3 18, densify 5), none tool-only.
- Chosen: option A. (1) tool out (kind manual, reason "NVIDIA driver/library mismatch after unattended-upgrade") for the rest of the campaign; va alone finishes. (2) The stopped run: a1 and a2 excluded as infrastructure failure (as O10), same run/seed re-queued as a3 on va (unpaired densify run; cross-host §8.2 PASS for fr3 allows either host; host recorded). Implemented as a one-off, locked, logged action (decisions.jsonl + progress) while drained — no change to the driver code; dry-run shown before applying. (3) No system change: no reboot of tool, no apt/unattended-upgrade config change — left to the user (root rule: system-level changes need the user).
- Rejected: B (leaves the k2 cell incomplete for an infrastructure reason); C (waits for the user and would mix two driver versions within one campaign).
- Results note: tool's driver env fact (580.178.04) stays valid for every tool run used (all finished before 06:49:39 CET); s11 to verify by run end times.

## S11-1 · 2026-12-04 · s11 session · s11 · Counted runs = 406 (not 405)
- Fact: runlists s06–s10 = 30/192/64/96/24 = 406 unique runs, each with a final ok attempt (`va:logs/data/s11_precheck.json`). The s06 campaign report's 405 / tool 117 came from the campaign state, where `fr3_clean_k0_fixed__xhost` (a1 ok on tool, 09:23:20 CET) carries the later duplicate-claim "skip" entry. Correct: 406 runs, va 288, tool 118 (10 xhost + 108 study runs). Nothing re-run; the results documents state the correction.

## S11-2 · 2026-12-04 · s11 session · s11 · One-off read-only helpers outside scripts/
- Chosen: `tools_s11/` on the hosts (local copies `scripts/s11_tools/`): `s11_precheck.py` (campaign end, run set, post checks, O16 end times), `s11_test_checks.py` (T1–T6: timestamp order, thresholds = val calibration, sha chain, opened copies = manifest hashes), `s11_tool_extract.sh` (copy the 4 lock/opening records va→tool with sha256 compare, frozen `open_test.py extract` on tool, frozen push), `s11_relay_test_opened.sh` (local relay of tool's opened copies). No file in `scripts/` added or changed (code set stays 5091f7ad… on both hosts), so no S02-19 copy and no s04 review scope change. Precedent: `tools_s05/` of the campaign.
- Alternative: adding them to `scripts/` (would change the frozen code set after the campaign; needs a drained copy and re-review).

## S11-3 · 2026-12-04 · s11 session · s11 · tool's opened test copies relayed through the local machine
- Facts: after `open_test.py extract` on tool (121 files, 0 mismatches), the frozen `s04_72_push_results.sh --with-opened-test` re-sends all tool run records (3387 files) at ≈ 10 KB/s; my wrapper's 50-min timeout ended it before the opened copies (last in the sorted list). Verification afterwards: every listed file present on va is byte-identical to tool's (only the two O16 `excluded_attempt.json` markers differ: both hosts wrote their own, va's kept by skip-old); 1516 tool-only files are not on va (117 `eval/poses.npz`, 1053 validation representative-view renders `eval/views/*`, 346 tool `logs/train` logs) — none used by scoring; relevant for s12 figures (renders of tool runs).
- Chosen: the 121 opened copies relayed tool → local → va (`--ignore-existing`, sha256 on both hosts, verdict `IDENTICAL 121 files`, `refine-logs/orchestration/s11_relay_test_opened_*.verdict`, va `logs/env/`). va then has 413 copies = all ok manifest rows; T6 checks each against the manifest hash.

## S11-4 · 2026-12-04 · s11 session · s11 · Exact ties q = q_min (finding, no change)
- Fact: q and q_min are fractions of views; validation has 8 run × score cells with q exactly = q_min, test 3. The reviewed float code (v2_score) classes 7 of the 8 stable (rule q ≥ q_min) and one degraded: `fr1_drift_yaw_0p00473degpm_k0_fixed`, unaligned score, q = 7/9, float sum one ulp below q_min. Its level stays mixed (1/2/0 vs 2/1/0, n = 3), no onset/collapse/other verdict changes.
- Chosen: report the reviewed code's verdicts unchanged (O15 rule: no criterion/verdict change); document the finding in both results documents (§9) and freeze it as the only allowed difference in `results_check.py`.

## S11-5 · 2026-12-04 · s11 session · s11 · `interaction_val.csv`
- `lock_manifest.py freeze-val` writes the fr1 interaction table as `outputs/fr1/report_val_frozen/interaction.csv` (sha256 in `val_frozen.json` key `interaction_val_csv_sha256`). Plan §10 names the file `interaction_val.csv`: byte copy `outputs/fr1/interaction_val.csv` (444), sha256 84f79734… = the frozen value (checked in R8).

## S11-6 · 2026-12-04 · s11 session · s11 · Results check and O15 reporting
- Results documents built from templates + facts + generated tables (`scripts/s11_build_docs.py`); independent scorer `scripts/s11_results_lib.py` (exact fractions, q_low and joint axes recomputed); `scripts/results_check.py` 112/112, negative controls 24/24; Codex review FAIL → FAIL → PASS (`refine-logs/results_review_s11.md`).
- O15 applied: (a)/(b)/(c) and ΔSSIM/ΔPSNR side by side; pose-kind (a) onset = "onset of a detectable change"; densify-by-(a) limitation; smallest-level table for all 8 kinds (val + test) shows the effect is not limited to pose kinds (fr1 val: pose_rot, pose_trans 2/4, blur 1/2; test: several others), with |ΔPSNR| < 0.1 dB in every such cell.

## O17 · 2026-12-04 · orchestrator · s11 review: count 406; tool-only files for s12
- s11 PASS (7/7, orchestrator re-checked T1–T6 on va, RESULTS_CHECK all_ok, negatives 24/24, pre-lock sealed scan 0 findings). Accept S11-1: counted runs = **406** (va 288, tool 118); the s06 report's 405/117 stays as written there with a pointer; all later docs use 406.
- S11-3 (1516 tool-only files missing on va: eval/poses.npz, val representative renders, train logs): s12 reads them **directly from tool over ssh** (files are readable; tool GPU is not needed) or from the local mirror `remote-mirror/tool/` — no tool→va bulk push (≈10 KB/s). Any figure that uses a tool file records host + path + sha256.
- S11-4 (float ties q = q_min, one cell; no level verdict changes) → s13 audit item.

## S12-1 · 2026-12-04 · s12 session · s12 · Figure inputs, location and tooling
- Inputs: only s11-locked products — `outputs/<scene>/report_val_frozen/` (validation; = `report_val`, byte-identical per s11) and `report_test/` (levels.csv, onset_collapse.csv, per_view.csv, scores_*.json, trajectory.csv, interaction.csv), `excluded_attempts.json`, `data/<scene>/{views,split}.json`; nothing re-scored. Primary score (aligned; = unaligned for the non-pose kinds) in every figure. Count 406 (O17) unchanged.
- Representative-view renders + GT frames: 67 runs, read-only — va 498 files, tool 117 files (13 tool runs; tool-only per S11-3/O17, read directly from tool over ssh); remote sha256 = local sha256; `.fig_cache/fetch_manifest.json` (gitignored, 316 MB) records host, remote path, sha256. No tool→va push.
- Test renders exist only in `sealed/`; `open_test.py` extracted metrics only, and plan §6.8 forbids any other reader of `sealed/` → `fig_renders_*` are validation only (stated in the caption). Curves, scores and joint figures have val and test versions; trajectory is split-independent (val/test tables byte-identical, checked F4).
- Location: built locally in `figures/` (+ `figures/data/figure_numbers.json`), copied to va `wp2v2/docs/figures/` (sha256 of all 41 files identical) next to `docs/results.md`; mirrored to `remote-mirror/va/docs/figures/`. No file in `wp2v2/scripts/` changed (s12 scripts are local `scripts/s12_*.py`, `figure_asserts*.py`).
- Plotting env: local venv `.venv-fig` (matplotlib 3.11.2, numpy 2.5.5, pillow 13.0.0; gitignored, like `technical-site/.venv`); no conda env touched. CPU only.

## S12-2 · 2026-12-04 · s12 session · s12 · Render selection rule and figure design choices (no verdict involved)
- `fig_renders_<scene>_val_<arm>_<kind>`: columns GT | clean k0 | last stable ℓ_S | first degraded ℓ_D | collapse ℓ_P (strongest tested level if no collapse), from the validation primary-score onset/collapse; a level shown twice becomes one column with both roles ("first degraded = collapse"); each level uses its smallest successful repeat k. Depth error = |rendered − GT| on supported pixels (GT > 0, accumulation ≥ 0.5, plan §3.3), magma 0–0.5 m (saturating), GT depth viridis 0–5 m, tiles downscaled ×2 (PIL BOX) so pixels can be re-derived exactly by the asserts.
- `fig_curve_*`: x = realized strength per repeat (run_meta `l_hat`), log; clean refs leave-one-out against the other 4 (for (b): mean PSNR of the other 4 minus own); same x range per kind and same (b) y range per kind across both scenes, splits and arms; (b) y range always contains the 1 dB line. `fig_trajectory_*`: log y with values < 1e-4 (unperturbed components, numerically 0) drawn as triangles at 1e-4 and stated in the legend/caption.
- Colours Okabe–Ito (colour-blind safe), classes also differ by marker shape / hatch.

## S12-3 · 2026-12-04 · s12 session · s12 · Captions in the result documents; results_check extension
- Captions (EN + ZH) are generated by `scripts/s12_captions.py` and inserted by `s11_build_docs.py` via a new `{{caption:NAME}}` placeholder at the end of Sections 4, 6, 7 of both templates (no new headings). Every caption number is recomputed independently in `figure_asserts.py` (F7) and the caption text built from those numbers must appear verbatim in both documents.
- `results_check.py` extended (allowed by the s12 brief): R0 rebuild includes captions; R1e strips `{{caption:…}}`; new R9 = `FIGURE_ASSERTS.json` all_ok and written by the current figure_asserts/s12_captions/s11_results_lib, captions from its numbers verbatim in both docs; caption numbers count as sourced for R1 only through R9. Negative tests N24–N26 added (caption number EN/ZH, caption removed). No check removed or weakened.

## S13-1 · 2026-12-05 · s13 session · s13 · Audit wording fixes in both result documents (no number, run, verdict or protocol change)
- Findings (chunked Codex audit, `refine-logs/audit/20261205_*.md`), each verified locally before the fix: A4 (static `sealed/` scan covers script source only), A5-2/A9-1/A9-2 ("well below"/远低于 not supported for fr3 `pose_trans` 0.683 vs 0.746 cm), A5-3 (§5: test list omitted the 1/4 degraded repeats of fr1 `pose_rot`/`pose_trans`; "two training seeds" ambiguous; "Any change … re-orders" stated as universal mechanism; q = mean of 5 four-reference sets not said), A5-4 (§6 obs. 3 overbroad for large translation jitter), A5-5 (§7: pose axes come from the frozen fallback, not from a tolerated level), A5-6 (§8: causal wording about the so3 − fixed time and the campaign wall clock), A6/A8 (results did not mention O14 thread limit / node-local output, O6, `--vis tensorboard`), A9-2 (ZH header asserted EN = ZH numbers without citing the check).
- Chosen: rewrite the sentences in both templates (`refine-logs/s11_docs_src/results_{en,zh}.md.tmpl`), rebuild, deploy EN to va (`docs/results.md`, backup `logs/data/s13_results.md.pre_s13_1`), sync. `results_check.py`: anchors for the new literal numbers (k = 0, 1 / k = 2, 3 / 5 four-reference sets) and two computed claims for the §6 obs. 3 ATE range (`ate_lo`, raises if the pattern does not hold); negative N27. No check removed or weakened.
- Alternatives: leave the WARN items as accepted (rejected: they are factual overstatements a reader would act on).

## S13-2 · 2026-12-05 · s13 session · s13 · §6 so3-vs-fixed table: describe the fixed columns instead of recomputing them (A5-4 FAIL)
- Fact: §6 said "coarse levels only (k = 0, 1)", but its `fixed` columns are the §4 level results over all repeats; at densified levels these include k = 2, 3 (8/24 fr1 cells, 9/24 fr3 cells; Codex A5-4). The so3 columns are k = 0, 1 (paired runs). Run pairing itself is correct (48/48 per scene, same condition and k, all on va).
- Chosen (A): state exactly what the columns contain (fixed = §4 level results incl. densify repeats; so3 = paired k = 0, 1), no number changed; re-audit decides whether this resolves the FAIL.
- Alternative (B): recompute the fixed columns from k = 0, 1 only — changes printed ΔPSNR values (e.g. fr1 pose_rot 0.0263 0.024 → 0.012) and one verdict word (fr3 test pose_rot 0.0132 mixed → stable) = new result numbers → human gate 4; not done by s13. If the re-audit keeps FAIL, s13 stops with `BLOCKED: gate 4 — A5-4` and B goes to the user.

## S13-3 · 2026-12-05 · s13 session · s13 · Provenance cross-check instead of re-evaluating (A1/A2)
- Finding: condition-check reports and metric files do not record the split-lock / per-view GT hashes themselves (the evaluator checks GT sha256 at run time and raises on mismatch; run_meta records `split_lock_sha256`; condition manifests record it too).
- Chosen: local read-only `scripts/s13_tools/provenance_check.py` over all 406 counted runs: run_meta split lock = current lock (both host mirrors equal), condition manifest sha256 = run_meta record and its split lock = current, eval_record ok with all checks true, condition-check record ok with the same manifest sha256 → 0 failures (`refine-logs/audit/s13_provenance_check.json`); negative controls (wrong lock, dropped run) exit 1.
- Alternative: re-run the evaluator to write per-view GT hashes into the metric files — needs GPU re-evaluation (gate 4); not needed because the run-time check is fail-loud.

## S13-4 · 2026-12-06 · s13 session · s13 · Wording fixes after the resumed re-audits (A8 re1, A9-2 re1)
- Finding A8 re1 (FAIL): the §9 O14 bullet said all va runs after the deploy ran with the thread limit; in fact the limit was first an A/B on va_gpu6 only and was set on both va slots from 13:50 CET 2026-12-03 (S05-9). Finding A9-2 re1 (WARN): the ZH header sentence "英文版（主版本）……两版的数字由 results_check（R7）核对一致" overstates R7 (set of numbers, integers < 10 excluded).
- Chosen: reword the O14 bullet in EN and ZH (node-local output after deploy; thread limit A/B, then both va slots from 13:50 CET; tool never); delete the ZH header sentence. `scripts/results_check.py`: TIME_OK takes 13:50 / 2026-12-03 only if DECISIONS S05-9 states them; anchors for the new literals. Text only: no number, run, verdict or protocol changed (no gate 4).
- Alternative: keep the header sentence and describe R7's exact scope — rejected, the later checker paragraph already says what is checked.

## S13-5 · 2026-12-06 · s13 session · s13 · Disclose the S03-6 / O4 probe rule in the results (A3)
- Finding A3 (WARN): the post-crossing record-only probe candidates (`strict=False`, mean over finite probe frames) were recorded in DECISIONS S03-6/O4 but not in the result documents.
- Chosen: a §9 bullet in EN and ZH stating the rule and that it changes no level; locks unchanged. Alternative: leave it in DECISIONS only — rejected, the reader of the results would not see the deviation from plan §4.4.

## S14-1 · 2026-12-06 · s14 session · s14 · Delivery docs built from templates with a number/link checker
- README.md + docs/{data,environment,training,evaluation,discussion}.md generated by `scripts/s14_build_docs.py` from `refine-logs/s14_docs_src/` with `{{fact:…}}` values from `scripts/s14_docs_facts.py` (mirrored run files); `scripts/docs_check.py` (C0 rebuild, C1 provenance of every literal number, C2 claims, C3 links/anchors over all 7 docs, C4 wording, C5 required content) + `docs_check_negative_tests.py` (P0 + N1–N9).
- Alternative: hand-written docs checked only by reading — rejected, the brief requires every number to be traceable to a source file.

## S14-2 · 2026-12-06 · s14 session · s14 · Reproduction helper in `tools_s14/` (outside the frozen code set) and cross-links in results.md
- `va:wp2v2/tools_s14/repro_ws.sh` (local copy `scripts/s14_tools/repro_ws.sh`) builds `wp2v2/repro_s14/`: copy of `scripts/` (code-list sha256 = `code_deployed.json`) + symlinks to frozen data and run records; kept outside `scripts/` so the frozen code list stays unchanged (as S11-2 for tools_s11).
- results.md (EN) gets one paragraph of links to the other docs (template `results_en.md.tmpl`); no number, verdict or other wording changed; ZH unchanged (byte-identical rebuild). Old version backed up as `va:wp2v2/logs/data/s14_results.md.pre_s14` (b6df8aae…). `FIGURE_ASSERTS.json` re-written so that its recorded input hash of results.md is current (R9); figure checks unchanged 1354/1354.
- Alternative: no cross-links in results.md — rejected, the brief asks results.md to link the new docs.

## S14-3 · 2026-12-06 · s14 session · s14 · Zero-context check deviations fixed in the docs (README errata 2)
- The zero-context agent reproduced everything (tests A 24/24, B 38/39 with the documented t24; condition rebuild hash- and file-identical; fr3 val re-score byte-identical; 3 numbers) and listed 7 wording deviations; all fixed in README §3–§4 and data.md §8, recorded as README errata row 2. New fact found while fixing: the last va test B run in the source workspace (2026-12-03 13:27 CET) was 38/39 too, t24 failing at the host-lock step while the campaign runner held that lock; README now says so instead of "passed on both hosts".
- Alternative: leave deviations as errata only — rejected, they are wording fixes with no number impact.
