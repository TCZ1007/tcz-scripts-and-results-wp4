# WP4 v3 code changes

Plan sections refer to `EXPERIMENT_PLAN.md` (§) and `DECISIONS.md` (ids). Part A = s02 (experiment-1 code). Part B
(new protocol) is written by s04.

## Part A — s02, bundle `wp4v3_bundle_20261216a`

Bundle on tool `wp4v3/code/wp4v3_bundle_20261216a/` (local copy of the new files: `../code/wp4v3_bundle_20261216a/`;
full mirror: `../remote-mirror/code/wp4v3_bundle_20261216a/`). Built by `scripts/s02_build_bundle.sh` from WP4 v2's
bundle **d** (`wp4v2/code/wp4v2_bundle_20261214d`, MANIFEST `7a0e2c5a…3729`, read-only): the 123 code/doc files of d are
copied byte-identically (verified against d's MANIFEST in the build), then the new files are added. **No file of d is
changed** (the build refuses an overlay file that would replace one). Version file `CODE_VERSION.txt`, file list
`MANIFEST.sha256` (final sha256 of the manifest file: see the s02 report). Used on `PYTHONPATH` only, never installed.

### A.1 New files

| File | Content | Plan |
|---|---|---|
| `robust3dgs/v3/__init__.py` | package marker | — |
| `robust3dgs/v3/exp1_math.py` | float64 numpy: E1 unit checks; Weiszfeld (T); weighted Kabsch + Huber IRLS with fallback (R); first frame (S); `estimate_all`; E6 check; S1 unaligned metrics (centre RMSE cm, mean/RMS rotation error deg, first-frame errors, RPE lag 1/10 as in v2); E4(c) invariance check; `rigid_inverse`, `apply_A` | E1–E3, E4(c), E6, S1 |
| `robust3dgs/v3/exp1_estimate.py` | P-est CLI: reads only `v2rec/cameras/step-030000.npz` (exact key list, step 30000, strict time order of names) + hashes of `config.yml`, `slim.ckpt`; requires the inventory's names and ckpt sha256; writes `A_{U,T,R,S}.json/.npy`, `A_index.json`, `estimate_record.json` (deterministic bytes) and `timing.json` (last); refuses to overwrite; fixed models need P == X bitwise and pass E6 before anything is written; exit 0/2/3/4/5 | E1, E5, E6, N1 (P-est) |
| `robust3dgs/v3/exp1_score.py` | P-score: `prepare` (A files verified against `A_index.json` and hex, E5 order estimator end < scorer start, ckpt sha equal, export vs v2 eval cameras ≤ 1e-5, norm scale = run_meta, kept names = export names, queries A_b⁻¹·G → scene with the old `norm.json`, U query = G bitwise, S1 trajectory metrics per branch, aligned ATE diagnostic, E4(c) per branch, stored P00 from `eval_v2/val_metrics.json`); `render` (GPU, neutral exposure: model `rgb` unchanged; PSNR/SSIM/LPIPS; depth own support and common support vs U); `summarise` (per-run means, R−U, R−P00, E7 identity check 0.02 dB); `--pose-only` (everything except rendering); val by default, test only with `--split test --allow-test` into `sealed_v3/`; never writes into the run dir | E5, E7, E8, S1, S2 |
| `robust3dgs/v3/exp1_explicit.py` | E4 explicit map transform check (GPU, s03): 5 val views round(linspace(0, n−1, 5)), branch R (T on fallback); render of the transformed map at G vs the unchanged map at A⁻¹G; max ΔRGB ≤ 1/255, PSNR ≥ 60 dB, depth rel ≤ 1e-4 on accumulation ≥ 0.5 in both | E4, JC10 |
| `robust3dgs/v3/map_transform.py` | SH rotation: D_l (l = 1..3) fitted in float64 by least squares on 64 Fibonacci unit directions with gsplat's own SH basis (`_eval_sh_bases_fast`); `transform_gaussians` (μ' = M_s μ, q' = q_R ⊗ q, scales unchanged, SH rotated); scene-frame matrix M_s = S_T A S_T⁻¹ from the old (T, s); apply/restore on a loaded model | E4 |
| `robust3dgs/v3/g1.py` | G1: inputs = the 12 historical H models (fr1/fr3 × k1/k2 × Clean, Rotation L5, Translation L5), each read from its completed score (`eval_v3/val_summary.json` + `val_metrics.json`, both hashed); per scene and condition median over k of (R−U) and (T−U) PSNR; G1 = ∃ condition with both scenes ≥ 0.3 dB in R−U or in T−U (JC1); any invalid gate input → not decided (`G1` null, exit 3), see I17; writes `g1.json` with the script's sha256 | K1, JC1, E2 |
| `robust3dgs/v3/sandbox.py` | N1 wrapper for P-est: `bwrap` with an empty root (`/usr`, `/etc`, `/sys` ro; `/bin`, `/sbin`, `/lib`, `/lib64` as the host's symlinks; `/dev`, `/proc`; tmpfs `/tmp` and `$HOME`; env (sys.prefix) ro; bundle ro; inputs = the run's `v2rec/cameras`, `config.yml`, `slim.ckpt` (+ `--extra-ro`, probes only); output rw), cleared environment, `strace -f -y -s 4096 --seccomp-bpf -e trace=%file,<forbidden calls> -o /proc/self/fd/N` (log opened by the host, `access/` masked, see I2, I14–I16); then the checker; exit = command's nonzero exit, else 0 (check PASS) / 7 (check FAIL); `--probe` / `--probe-fds` / `--probe-uring` run the negative-control probes | N1, JC8 |
| `robust3dgs/v3/check_access.py` | strace log parser (pid prefix, unfinished/resumed, quoted strings incl. truncation flag, `N</path>` and `AT_FDCWD</cwd>` annotations, dirfd-relative paths, chdir) and checker: every path inside an allowed prefix or one of its ancestors, no deny pattern (`norm.json`, `pert.npz`, `split.json`, `eval_v2`, `sealed`, val/test frame basenames from the scene's `split.json`, …; `wp4v2/outputs` only through the bound inputs), no strace error, expected `execve`, symlink scan of the input binds | N1 |
| `robust3dgs/v3/probe_open.py` | negative-control probe: exit 0 if `open` fails with ENOENT/EACCES/ENOTDIR/ELOOP, 1 if it opens, 2 otherwise | N1 |
| `robust3dgs/v3/probe_fds.py` | control (h)/(i): descriptor table inside the sandbox and stdin; exit 0 iff only 0 (/dev/null), 1, 2 (pipes) and stdin empty | N1 (I16) |
| `robust3dgs/v3/probe_uring.py` | control (j): calls `io_uring_setup` inside; the checker must FAIL ("forbidden call") | N1 (I16) |
| `tests/v3_common.py`, `tests/test_v3_{estimator,score,map_transform,checker,g1}.py` | offline tests (CPU), see A.3 | §4 s02 |

### A.2 Interpretations (no frozen value changed)

| Id | Where | What | Why / evidence |
|---|---|---|---|
| I1 | `exp1_math.estimate_S` | E3 "A_S = X_0 P_0⁻¹" is stored as its nearest rigid transform: R_S = proj_SO3(R_X0 R_P0ᵀ), t_S = C(X_0) − R_S C(P_0); bitwise-equal X_0, P_0 → A_S = I exactly. The deviation from the literal product is recorded per model (`dev_from_X0_invP0_max`). | The exported rotations come from float32 and are orthonormal only to ~1e-7 (E1 allows 1e-5), so the literal product is not exactly rigid and breaks the frozen E4(c) tolerance (1e-9 m): pairwise centre distances change by 4.2e-8 m (fr1 Rotation L5 k1 H), 3.5e-7 m (fr3 Rotation L5 k1 H), 9.2e-8 m (fr1 Clean k1 H); the rigid form gives ≤ 3.6e-15 m. The two differ by ≤ 6.9e-8 (max abs matrix entry). Evidence `wp4v3/logs/env/s02_literal_S.log` (`scripts/s02_literal_S.py`); test `test_S_real_deviation_recorded_and_needed`; with exactly orthonormal input the result equals the literal product to 1e-13 (`test_S_exact_on_orthonormal_input`). E6 (identity for fixed models) is unaffected (bitwise branch). |
| I2 | `sandbox.py` | the frozen strace command (`strace -f -y --seccomp-bpf -e trace=%file`, inside the sandbox, log `access/strace.log`) gets `-s 4096` (full path strings; a truncated string fails the check) and traces, in addition to `%file`, the calls that reach files without a pathname (`io_uring_setup`, `io_uring_enter`, `io_uring_register`, `open_by_handle_at`, `recvmsg`, `recvmmsg`; a stricter extension of the frozen filter), writes the log through an inherited descriptor (`-o /proc/self/fd/N`, the host opens `access/strace.log` before the sandbox starts); inside, `access/` is masked by an empty read-only tmpfs, and the traced command is started as `/usr/bin/sh -c 'exec N>&- && exec <command>'` so that no traced process holds the log; stdin = /dev/null, only stdout/stderr pipes and N are passed (`close_fds`) | Codex C4: the log must not be reachable or writable by the traced process; the frozen wording (strace inside, `access/strace.log`) still holds |
| I3 | `check_access.py` | ancestors of an allowed prefix (e.g. `/home`, `/home/ryan/ws/vamr/wp4v2/outputs/fr1`) are allowed as paths (path resolution by the dynamic loader / Python touches them); deny patterns still apply to them | otherwise every run fails on `stat` of parent directories |
| I4 | `sandbox.py`, `check_access.py` | the tmpfs `$HOME` and `/tmp` are not allowed prefixes for reads of host files (they are empty tmpfs inside); a path under the real `$HOME` outside the binds fails the check (negative control f) | N1 "nothing outside the binds" |
| I5 | `check_access.py` | negative control (g) (planted symlink): the checker scans every input bind for symlinks and FAILs on any | N1 (g); packages must hold no symlink |
| I6 | `map_transform.py` | the 64 fit directions are a Fibonacci sphere (deterministic); unit test rotation set = identity, 3 axis rotations, 3 random (seed 20261216) | E4 fixes "64 fixed unit directions" without naming them |
| I7 | `exp1_score.py` | E4(d) CPU part = `--pose-only` (A files, queries, hashes, trajectory metrics without rendering); the rendered E4(d) and the E4 explicit render check run in s03 (GPU) | s02 has no GPU |
| I8 | `exp1_estimate.py` | the inventory hashes (`train_names_sha256`, `ckpt_sha256` of `data/exp1_inventory.tsv`) are required arguments | Codex C1: the record must name the inventoried model |
| I9 | `exp1_score.render` | branch U renders the dataparser's own held-out camera unchanged (the original-G camera of v2's dataparser; equal to v2's P00 camera only where v2's alignment was the identity); the recomputed `metric_to_scene64(G)` is only compared with it (check ≤ 1e-5, a sanity bound, not a frozen value: transforms.json stores float32; measured 1.3e-7 on fr1 Rotation L5 k1 H, `test_queries_independent_conversion`); T / R / S write their query | Codex C2: U = the original query G, not a recomputed copy; selection in `set_query_camera` (test `TestQueryCamera`) |
| I10 | `exp1_score.py` | stored P00 (`eval_v2/<split>_metrics.json`) is required: a missing file, a missing view or a non-finite P00 PSNR fails the checks (exit 5); E7 applies only where v2's alignment was the identity (`E7_applicable`) | Codex C2: fail closed |
| I11 | `exp1_score.py` | `--split-json` (GT swap of E4 (d)) may change poses only: frame names, order and split labels must equal the canonical `split.json`, otherwise refused (exit 5) | Codex C2: no relabelling of test frames as val |
| I12 | `exp1_score.py` | `--out-root` must be named like the run and lie under an allowed root (`WP4V3_OUT_ROOTS`, default the two wp4v3 `outputs` paths) | Codex C2; "nothing of WP4 v3 outside `wp4v3/`" |
| I13 | `exp1_explicit.py`, `map_transform.py` | the explicit check renders only if every input check of the scorer's `prepare()` passes (otherwise record + exit 5); means are moved by the exact conjugate M_s = S_T A S_T⁻¹ (so the camera equivalence holds exactly for positions), orientations and SH by the SO(3) projection of its rotation block, whose deviation is bounded by 1e-6 (sanity bound; measured 2.7e-9 fr1, 7.7e-10 fr3, `TestFrozenConstants.test_rot_block_bound_real_T`) | Codex C3 |
| I14 | `check_access.py` | fail-closed parsing: every line must be a complete call, an unfinished call resumed by the same pid (or ended by its exit), an exit or a signal line; a NUL byte, an unparsed line, a resumed call without its start, an unfinished call that neither resumes nor exits are violations; completeness = physical line 1 a successful execve, every pid seen has an exit (or killed) line, the last line is the exit of the first process with the command's exit code; forbidden calls (binds.json `forbidden_calls`: io_uring_setup / _enter / _register, open_by_handle_at, recvmsg, recvmmsg) are violations whether they succeed or not; relative paths resolve against the dirfd printed right before each string (two-dirfd calls handled per string); without such an annotation they resolve against the initial cwd only while no chdir / fchdir has succeeded, afterwards they are violations (cwd per pid unknown under `trace=%file`); deny patterns add `eval_v2`, `eval_v3` (stored records); paths in the masked `access/` are violations | Codex C4 |
| I15 | `sandbox.py` | `--extra-ro` only with a probe (negative control g); the output folder must lie under an allowed root (`WP4V3_OUT_ROOTS`) and be new or empty (no pre-planted file can be read through the rw bind); refusals happen before any state is created (`TestSandboxRefusals`) | Codex C4 |
| I16 | `probe_fds.py`, `probe_uring.py`, `scripts/s02_negctl.py` | three controls added to N1's (a)–(g): (h) inside, only descriptors 0 (/dev/null), 1, 2 are open and stdin is empty; (i) a GT file opened by the launching process as an inheritable descriptor does not reach the sandbox; (j) an `io_uring_setup` inside is in the log and the checker FAILs ("forbidden call"). Threat model recorded in `check_access.py`: the empty root is the guarantee (the estimator is our own deterministic code), the log is the record. `/dev` stays `--dev-bind /dev /dev` as frozen in N1 (GPU for P-solve / P-map); on tool `ryan` is not in the `disk` group, so raw block devices are not readable | Codex C4 |
| I17 | `g1.py` | G1 reads each gate model's completed score (`eval_v3/val_summary.json`, written last by the scorer) together with its per-view table (`val_metrics.json`); a model is valid only with run_id, method H, split val, branches U/T/R/S, `checks_pass` true, the summary's `n_views` = the table's view list and the summary's `dpsnr_vs_U` = the value recomputed from the table (≤ 1e-9 dB, same-run consistency, not a frozen tolerance). Any invalid gate model → G1 **not decided** (`"G1": null`, exit 3, problems listed), never true/false. R_fallback_T (E2) → Δ_R := Δ_T explicitly (the render's per-view \|R − T\| is recorded). The 12 non-gate H models are not read. Output adds both files' path + sha256, `fired_conditions`, `decided` | Codex C5 (K1 and the rule itself unchanged) |

### A.3 Frozen tolerance → test

| Frozen value (DECISIONS) | Test |
|---|---|
| E4(a) shift 1e-5 m; identity case 1e-9 m | `test_v3_estimator.TestWeiszfeldAndT.test_E4a_shift_{real,real_rotation_condition,identity_case}` |
| E4(b) 5° about (1,1,1)/√3 + 0.10 m: 1e-8 rad, 1e-8 m | `TestRobustRigid.test_E4b_{real_clean,real_rotation,identity_input}` |
| E4(c) 1e-9 m / 1e-9° every branch | `TestInvariance.test_E4c_{clean,rotation,translation_fr3,yaw_fr3}`; scorer per branch (`test_v3_score`) |
| E4(d) GT independence | `scripts/s02_e4d.py` (sandbox vs normal byte-identical, swapped GT) + `test_v3_score.test_queries_and_hashes` |
| E4 SH: D_lᵀD_l − I ≤ 1e-10; 1000 dirs (seed 20261216), c ∈ U[−1,1]: ≤ 1e-10 | `test_v3_map_transform.TestSHRotation` |
| E4 explicit render 1/255, 60 dB, depth 1e-4, 5 views | `exp1_explicit.py` (s03, GPU); rule on known inputs `test_v3_map_transform.TestCompare`; literals `TestFrozenConstants`; apply/restore `TestApplyRestore`; CPU projection equivalence with gsplat's own projection `TestProjectionEquivalence` |
| E2 Weiszfeld floor 1e-6 m, ≤ 50 it, stop < 1e-6 m; start = coordinate median | `TestGolden.test_weiszfeld_{start_floor_stop_closed_form,fermat_point,matches_reference}` |
| E2 R: δ = max(1.5 median r0, 0.01 m), 10 refits, det +1 (1e-9); fallback n < 3 or sv2/sv1 < 1e-3 | `TestGolden.test_{robust_R_matches_reference,kabsch_exact_weighted,fallback_boundary}`, `TestRobustRigid.test_{delta_rule_and_floor,fallback_collinear_and_small,reflection_corrected}` |
| E3 frame 0, A_S | `TestFirstFrame` |
| E6 A_T, A_S bitwise I, A_R ≤ 1e-9 | `TestE6Identity`; `scripts/s02_e6_fixed.py` on the 24 fixed models |
| E1 unit checks (10 m, 1e-5, det) | `TestUnitChecks` |
| E7 identity check 0.02 dB | `test_v3_score.TestSummaryHelpers.test_E7_identity_check` |
| S2 own support (ref > 0 finite, pred finite, acc ≥ 0.5) and common support | `test_v3_score.TestSupportMasks` (adversarial pixels, same mask as v2's `depth_metrics`) |
| S1 / query frame conversion | `test_v3_score.TestScorePoseOnly.test_queries_independent_conversion` (independent oracle, transforms.json camera) |
| K1/JC1 G1 rule 0.3 dB (inclusive, exact float boundary), median of k1/k2, per-scene R or T; fail closed on invalid inputs (I17) | `test_v3_g1` (21 tests) |
| N1 negative controls (a)–(g) (+ controls h, i, j) | `scripts/s02_negctl.py` → `outputs/s02_tests/s02_negctl.json`; parser/checker unit tests `test_v3_checker` (adversarial logs, sandbox refusals) |

### A.4 Bundle b (s03, plan revision V1)

Bundle **`wp4v3_bundle_20261216b`** (tool `wp4v3/code/`, MANIFEST sha256 `943064c5f3c739d192aa6a0f61b1b2e4913afee98064e13642b416f3aef46faa`,
142 files; local copy of the changed files: `../code/wp4v3_bundle_20261216b/`). It was built by `scripts/s03_build_bundle_b.sh`
as bundle a plus three replaced files; the script refuses any other overlay file. The MANIFEST diff a → b
(`wp4v3/logs/env/s03_bundle_a_to_b_manifest_diff.txt`) contains exactly these three files, and no file name was added or removed:

| File | Change | Reason |
|---|---|---|
| `robust3dgs/v3/exp1_explicit.py` | `compare()`: pass per view = PSNR ≥ 60 dB **and** `numpy.quantile(per-pixel max-channel \|ΔRGB\|, 0.999)` ≤ 1/255 **and** `numpy.quantile(depth rel on the frozen support, 0.999)` ≤ 1e-4 (no supported pixel → fail). It now also reports `rgb_p999_abs`, `depth_rel_p999`, `n_pix_rgb_gt_tol`, `n_depth_rel_gt_tol` and `pass_frozen_max_rule` (the old rule), and the record carries `rule`, `quantile` and `n_pass_frozen_max_rule`. New constant `QUANTILE = 0.999`; `RGB_TOL`, `PSNR_MIN_DB`, `DEPTH_REL_TOL`, views, branch and render path are unchanged | plan revision V1 (EXPERIMENT_PLAN s03; DECISIONS E4 rev. V1, JC10 rev. V1): the frozen per-pixel maxima lie below the float32 rasterizer's noise floor (`orchestration/s03_report.md`) |
| `tests/test_v3_map_transform.py` | `TestCompare` rewritten for V1 (8 tests on a 100 × 100 image): identical inputs; exact inclusive boundaries (p99.9 = 1/255 and = 1e-4 pass, the next float above fails); an isolated RGB outlier passes V1 but fails the max rule; RGB p99.9 just below / above 1/255; per pixel = largest channel; the PSNR rule; the linear-quantile definition (9 vs 10 outliers out of 10000); depth p99.9 just below / above 1e-4 with the support mask (accumulation, non-finite, empty support). `TestFrozenConstants` adds `QUANTILE == 0.999` | covers the revised rule and its boundaries |
| `CODE_VERSION.txt` | new name, base = bundle a, list of changes | — |

Offline tests on tool, CPU: **114 tests OK** (`wp4v3/logs/env/s03_tests.log`, bundle b MANIFEST `943064c5…`). The 110 tests of s02 are all still present; `TestCompare` went from 4 to 8 tests.

Build history: the first build of b (MANIFEST `8fdcd50e…`, 113 tests OK, `logs/env/s03_{build_bundle_b_first.txt,tests_first_build.log}`) was reviewed by Codex. Its WARN was a MINOR test-coverage gap: the exact inclusive boundary was not pinned. b was then deleted and rebuilt with `test_inclusive_boundaries` added; nothing had used it (no output or record references it). Review records: `code_review/20261216_s03_bundle_b{,_re1}.md`.

## Part B — s04, bundle `wp4v3_bundle_20261216c` (new protocol)

Bundle **`wp4v3_bundle_20261216c`** (tool `wp4v3/code/`, MANIFEST sha256
`4bbedb8a641c5e8f62eea6bebb359ddf893f6446a955d040e86a10d8abfd341b`, 171 files; local copy of the added files:
`../code/wp4v3_bundle_20261216c/`). Built by `scripts/s04_build_bundle_c.sh` (pushed by `scripts/s04_push_build.sh`) as
bundle b plus an overlay. The script refuses an overlay file that exists in b (only `CODE_VERSION.txt` may be replaced),
a symlink or a `__pycache__`. The MANIFEST diff b → c (`wp4v3/logs/env/s04_bundle_b_to_c_manifest_diff.txt`) holds
**29 added files + `CODE_VERSION.txt`**: 0 removed, 0 other changed. Every bundle-b file, including all files experiment 1
uses, is byte-identical. Build log: `wp4v3/logs/env/s04_build_bundle_c.txt`. The first build attempt stopped at its own
diff check because `comm` ran under the default locale while the lists were C-sorted
(`s04_build_bundle_c_attempt1_comm_locale.txt`). The script was fixed (`LC_ALL=C comm`), the unused directory deleted,
and the bundle rebuilt.

### B.1 Generator copy (`wp2gen/`, DECISIONS K5, deviation DV1)

The s00 env facts list 8 generator files under `wp2v2/scripts`, and all 8 were copied (DECISIONS K5 says "11 W2 files";
see I18). At copy time the sha256 of each copy equalled both the s00 facts and the local mirror
`../wp2-v2-degradations/remote-mirror/tool/scripts/`. Five copies are unchanged; three carry the documented Mixed change.

| File | sha256 original (= s00) | sha256 in bundle c | Change |
|---|---|---|---|
| `s03_10_prepare_scene.py` | `09e240c8ccd646e43e030f559234f4425020c080182709a8762fcba3c2d14bce` | same | none |
| `s03_20_norm.py` | `64ba55d641802872224e97873a581103ba5bf1120da4d2a04a757ef3fd536ef4` | same | none |
| `s03_60_make_condition.py` | `04d16fc1ba0a1458e2bf91c4421a706e4e19b61da0c8a69920dc757bbb95b1c3` | same | none |
| `tum_lib.py` | `34ceb63099a657db250d19c87671e48e9fe0fee6929f2fa491ec5a20ca098c0e` | same | none |
| `v2_pert.py` | `3de15c2fda16f9d09b34023735198c87a60b2fb53cc2fde4465e396da0a27ed2` | same | none |
| `v2_common.py` | `f2956571241cf8b9e91c77b5224039fc9d080899e12ea14983d8f06b42416155` | `141c8a79714f31b6181294409e579876ccdd3f960da0d01be3a1fac2df65c721` | after `JOINT_PAIRS`: `JOINT_PAIRS = JOINT_PAIRS + (("pose_rot", "pose_trans"),)` and `JOINT_PAIRS_ALL_SCENES = (("pose_rot", "pose_trans"),)` (4 lines incl. comment) |
| `v2_cond.py` | `4f03c72118849043e0f367420bc4e253374ce7c1147d488c60035308491cec5c` | `c33e587fe8851e66b3f4313cef33cfaf00076077cac94e8c51c6245b0669a6f4` | line 294 scene guard `if len(comps) == 2 and scene != "fr1"` gains `and tuple(c[0] for c in comps) not in V.JOINT_PAIRS_ALL_SCENES` (+1 comment line) |
| `s03_70_check_condition.py` | `cb2cfa50711dabd2006ab8d29f32e1f70b35dabef0578be4a4059ef35aec7ece` | `4cdc418173bf2321d313523735a6cf1ac457398051040709f35ade2d9fa71c42` | P02 for the Mixed pair: the two single-kind invariants are replaced by the joint one (rotations of `c2w_input` bitwise = rot-only `pose_chain`, centres bitwise = trans-only chain; same context, level, k); every other item unchanged |

The generator runs from its own workspace (`scripts/s04_gen_ws.sh`): `<GEN>/scripts` → `<bundle>/wp2gen`, scene entries
are linked read-only to `wp2v2/data` except `conditions/`, and `<dirname GEN>/wp1` → `wp1` (`v2_common.raw_dir`).

### B.2 New files (bundle c)

| File | Content (DECISIONS ids) |
|---|---|
| `configs/wp4v3/methods.yaml` | frozen (= round-1 exp_linear flags), nf (= v2 H), robust, robust_origpc, robust_nf, cf, cl (`lock_first_frame`), robust_ks; keys `input`, `solve`, `cloud` (N4, N6) |
| `robust3dgs/v3/proto.py` | frozen constants R1–R7, N5 seeds, N11 export points, package file lists; float64 SE(3) helpers (`so3_exp` with 2 sin²(θ/2)/θ², `so3_log` exact near 0 and π) |
| `robust3dgs/v3/package.py` | P-gen: frame pool (training frames only, sha256 = split.json), N cell (K4 `cell_norm` = WP2 `compute_norm` on X; N2 transforms, X.npz, norm_cell.json, cloud N8 built twice; score/ for P-score, N3), C input (N13), Y packages (from sandboxed P-solve outputs), N2 scan `verify_pkg`; staged build + atomic rename, names confined |
| `robust3dgs/v3/match_v3.py` | R1/R2: K8 functions of bundle d, ratio 0.8, gaps 1/3/10, nearest-pixel depth, 0.1–5 m, 4×4 round-robin grid sampling ≤ 128 with SeedSequence([20261216, scene_id, i, j]); cache keyed by scene, frames + sha256, K, w×h, parameters |
| `robust3dgs/v3/ransac.py` | R3 RANSAC (512, 5 cm, 16/16, non-collinear 1e-2, SVD ratio 1e-12, reasons) and R7 Uniform |
| `robust3dgs/v3/pose_graph.py` | R4–R6 Huber pose graph (edges 5 cm / 3°, priors 20 cm / 10°, IRLS, LM, ≤ 30 iterations, end states, fallback Y = X) |
| `robust3dgs/v3/solve.py`, `psolve.py` | P-solve inner process (match / solve, cloud from Y) and host wrapper (N1 sandbox, access check, package-kind rules, N13) |
| `robust3dgs/v3/r8_known_answer.py` | R8 (a)–(g) on a reference trajectory (CLI `--split-json --out`; GT only in tests) |
| `robust3dgs/v3/train_v3.py`, `ns_train_v3.py`, `pmap_inner.py`, `lock.py` | P-map host wrapper (methods file, command, D10 eval off, N13 lineage, sandbox, access + cache checks), launcher (N11 export patch, N12 lock install, cost), inner process (training, post-processing, record checks, delivery), first-frame lock |
| `robust3dgs/v3/score_v3.py` | P-score: `run` (U at the original query; S / P00 diagnostics; fail closed before rendering), `traj` (S1, N15, R9), `input`, `pair` (S2 common support); S6 cost merged into the run's cost.json |
| `robust3dgs/v3/sandbox_v3.py`, `probe_gpu.py` | N1 profiles P-solve / P-map (bundle b's builder and checker unchanged), negative-control probe, GPU probe |
| `robust3dgs/v3/config_diff.py` | N6: v3 config (tyro, from `train_v3.ns_command`) vs the historical config.yml, classified package / eval / export / added / inactive / other; PASS iff no "other" |
| `tests/test_v3_{pose_graph,match,lock,newproto}.py` | 51 new offline tests (CPU) |

### B.3 Interpretations (no frozen value changed)

| ID | Where | Interpretation | Reason |
|---|---|---|---|
| I18 | `wp2gen/` | "11 W2 files" (K5) read as the 8 files the s00 facts list for the generator; all 8 copied | s00 is the measured file list; the other names are not generator files |
| I19 | `train_v3.run_id` | run id = condition base without its `_k<k>` data-seed suffix + `_k<k>_<method>` (refused if the cell's k ≠ run k) | N4 naming `<cell>_k<k>_<method>` would otherwise double the seed |
| I20 | `match_v3.depth_at` | "nearest pixel (round)" = floor(x + 0.5) (half-up), not banker's rounding | deterministic, conventional pixel rounding |
| I21 | `pose_graph.solve` | a first trial step with ‖δ‖∞ < 1e-10 is counted as converged without being applied; a Cholesky failure at a non-final damping is a rejected retry (λ ×10); only a failure at the largest damping of an iteration is a numerical failure | R6 names the convergence test and "Cholesky failure at the largest damping" |
| I22 | `lock.py` | N12 lock = mask of camera index 0 in the forward pass of both split groups + gradient hooks zeroing its rows; the mask is a plain attribute, not a buffer (state-dict keys equal cf's) | P_0 = X^C_0 exactly with no Adam update (moments stay 0, weight decay acts on a zero parameter) |
| I23 | `package.scene_matrices` | training matrices are computed in one float32 torch batch of the training frames only (WP2's `apply_T_poses` ran on all frames) | shown equal for Clean: training matrices equal WP2's for both scenes, max difference 0 (`pkg` check) |
| I24 | `pmap_inner.py`, `train_v3.py` | P-map post-processing (slim checkpoint, metric camera exports, record checks) and `delivery.json` are written by the inner sandboxed process; the access check and cache verification run on the host afterwards and set run_meta `ok` | delivery is part of the method; the checker must see the whole process tree |
| I25 | `ransac.uniform` | R7 "SVD finite" = finite R, t and singular values (no cross-covariance ratio test, which is R3's) | R7 lists only the three acceptance tests |
| I26 | `psolve.py`, `train_v3.n13_lineage` | known start (robust_ks) and cf / cl may use the N package only where no C package exists (Clean, drift); a Y package records the kind of the package its solve read | N13 "Clean and drift: the N package is used" |
| I27 | tests | new test modules `test_v3_*`; `sandbox_v3.py` is a new file next to bundle b's `sandbox.py` (reused unchanged) | bundle b must stay byte-identical |
| I28 | `solve.py`, `score_v3.py` | P-solve writes `edges_solve.npz` (estimates only, no GT); R9 diagnostics go to `eval_v3/edges.json` written by P-score | R9: diagnostics never in a package or a method's output |
| I29 | `package.depth_names` | the registered depth file of each training RGB comes from POOL_MANIFEST (= split.json `depth`); depth timestamps differ from RGB timestamps | the first scratch build read `depth/<rgb ts>.png` and failed ("bad depth image") |
| I30 | `config_diff.py` | N6 class "inactive" = `optimizers.camera_opt*` entries absent from the historical round-1 config while the v3 camera optimizer mode is `off` (no pose parameter group exists); the v3 config is built with the reference run's seed | the frozen round-1 config has no pose optimizer; its seed is k0 |
| I31 | `sandbox_v3.base_env` | inside both profiles HOME, XDG_CONFIG_HOME, XDG_DATA_HOME (and for P-map FONTCONFIG_FILE with a fonts.conf listing `/usr/share/fonts`, ROCM_HOME) point into the run's own output folder; PATH adds `/usr/sbin:/sbin` (ldconfig for triton) | the GPU probe showed the NVIDIA driver (`~/.nv`), fsspec, fontconfig and torch's cpp_extension probing home and system paths; the host `$HOME` stays an empty tmpfs and any access to it is a violation |
| I32 | `sandbox_v3.stage_torch_hub` | the model's LPIPS metric loads the torchvision AlexNet ImageNet checkpoint (`alexnet-owt-7be5be79.pth`) when the splatfacto model is built. With no network inside, construction fails without it. The host copies the file from the sha256-verified copy `wp4v3/.torch_hub` (`TORCH_HUB_MANIFEST.json`, made by `scripts/s04_torch_hub.sh` from the existing cache) into the run's own TORCH_HOME inside the run folder, which N1 lists, and checks the bytes. It is **not** an extra read-only bind. The host copy is verified before and after each run | library resource, no experiment data. An earlier dev version bound the copy as a cache; Codex B7 flagged that as outside N1's bind list, so it was changed to staging. **Flagged to the orchestrator** in the s04 report |
| I33 | `probe_gpu.py` | the GPU probe renders in eval mode (`pipe.eval()`), one render of the first training frame | splatfacto's training-mode `get_outputs` needs the trainer's optimizers |
| I34 | `score_v3.run` | every pre-render check gates loading/rendering; delivery errors write a refusal record (exit 5); non-finite per-view values and empty-support depth are `null` (missing, counted), never NaN | S2 "missing view", strict JSON |
| I35 | `r8_known_answer.py` | cases (a)/(b): `default_rng(20261216)`; other seeded cases (c), (d), (f), (g): `SeedSequence([20261216, case])`; synthetic offline tests use a 40-frame trajectory (case (c) did not pass on an earlier 30-frame synthetic trajectory; the real-data R8 runs on the fr1 reference trajectory) | R8 names seed 20261216 for (a); "seeded" for the others |

### B.4 Changes made after the Codex review (s04, B1–B7; records `code_review/20261216_s04_B*.md`)

- Packager (B2): output names confined to one path component; staged build + atomic rename; Y packages only from P-solve runs with exit 0 and access PASS, X/Y bound to the solve record's hashes; `verify_pkg` also rejects a symlinked package, train/ or pool root, re-checks the pool, recomputes the training matrices from X (Y), checks applied_transform, held-out poses in X/Y arrays, and binds the cloud to its manifest / solve record / N package; an unknown `cloud_poses` value is a problem.
- Wrapper (B3): `n13_lineage` (I26).
- Matching (B4): scene and scene_id in the cache key; live pool hashes re-checked on load; SVD non-convergence → rejection, not an exception.
- Pose graph (B5): `so3_log` near π normalises the axis (before: norm off by √(1−cos θ) for θ > π − 1e-4); R8 seed for (a)/(b) (I35).
- Scorer (B6): fail closed (I34); a latent KeyError fixed (`checks["delivery"]` had no `pass` key); `pair` subcommand (S2); S6 scoring cost incl. reserved peak memory into the run's cost.json; edge-array lengths checked.
- Sandbox (B7): AlexNet staging instead of a bind (I32).

### B.5 Bundle d (s05, orchestrator decision O9)

Bundle **`wp4v3_bundle_20261216d`** (tool `wp4v3/code/`, MANIFEST sha256
`35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49`, 172 files; local copy of the changed files:
`../code/wp4v3_bundle_20261216d/`). Built by `scripts/s05_build_bundle_d.sh` as bundle c plus an overlay. The script
refuses any overlay other than exactly these three files, and the bundle is made read-only after the build. The MANIFEST
diff c → d (`wp4v3/logs/env/s05_bundle_c_to_d_manifest_diff.txt`, build log `s05_build_bundle_d.txt`) is 0 removed,
1 added and 2 changed. `check_access.py` is byte-identical (`53319a95…`), and so is every file of bundles a/b/c other
than the two changed ones.

| File | Change | Reason |
|---|---|---|
| `robust3dgs/v3/pmap_inner.py` | line 108: `subprocess.run(spec["command"], cwd=str(rdir), …)` → `subprocess.run(spec["command"], …)` (+ two comment lines). sha256 `c9c66a20…` → `2021d905…` | Inside the sandbox, `cwd=rdir` is a no-op `chdir`: bwrap already starts in rdir (`sandbox.py:89`, `train_v3.py:238`). After any successful chdir, the N1 checker fails closed on every relative path. Every P-map run therefore failed its access check (611–622 violations, all Python import-system `stat`s of relative pseudo-paths). With the chdir neutralised in the log, the checker passes with 0 violations (s05 report) |
| `tests/test_v3_pmap_cwd.py` (new, `aa44ee21…`) | static AST check: no `cwd=` in any `subprocess.*` call of pmap_inner.py, no `chdir` / `fchdir`. Mock: `main()` with `subprocess.run` patched is called once, without `cwd` | regression. Both tests FAIL on bundle c (`logs/env/s05_tests_regression_on_bundle_c.log`) |
| `CODE_VERSION.txt` | new name, base = bundle c, the change list | — |

- **Offline tests** (CPU, tool): **167 tests OK** (`wp4v3/logs/env/s05_tests.log`; 165 of bundle c + 2 new).
- **Codex review:** PASS with no finding (`code_review/20261216_s05_bundle_d.md`).
- **s05 outputs reused unchanged:** condition folders, pools, packages, match caches, the 96 pose graphs and the
  trajectory metrics. They were produced by `wp2gen/`, `package.py`, `match_v3.py`, `ransac.py`, `pose_graph.py`,
  `solve.py`, `psolve.py` and `score_v3.py` (traj / input), all byte-identical in d.
