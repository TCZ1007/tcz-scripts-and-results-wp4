# Experiment Audit Report — WP1 baseline (TUM fr3/long_office_household, splatfacto v1.1.5)

**Date**: 2026-11-29
**Auditor**: Codex (gpt-5.6-sol, ultra reasoning, read-only), cross-model; the executor (Claude) only collected paths and wrote this report from the reviewer's output. The audit was run in several parts because of Codex usage limits (part 1 thread `01a2233f-…`, parts 2–4 thread `01a224d1-…`).
**Scope**: WP1 baseline and evaluation protocol. Not a new method: no claim, no multi-seed; B0b is one same-seed rerun, not variance.

## Overall Verdict: FAIL (documentation wording only)


## Integrity Status: fail

No data leakage into training, no fake GT, no number mismatch in any empirical table cell. The FAILs are false or unsupported statements in the documents (3 items), all fixable by editing text. Two WARNs concern evidence that is not in the local mirror and a test-set monitoring protocol issue.

## Re-audit 2026-11-29 (after the wording fixes; only previously non-PASS items touched by the edits)

Codex (gpt-5.6-sol, same thread) re-read the edited files. Checks 1, 2, 5, 8 (WARN, nothing changed) and 6 (PASS) were not re-run; their verdicts above stand.

| Item | Before | Re-audit | Evidence |
|---|---|---|---|
| 7.1 "噪声底" for ε | FAIL | PASS | No live file treats ε as noise floor/variance/CI/threshold; only the dated `*_20261124_105934.md` archives keep the old wording (not edited). `0.18 dB` std is across 32 views, not ε. |
| 7.2 significance use (PLAN:28 vs :215) | FAIL | PASS | PLAN:28 now forbids significance inference; consistent with :215. |
| 7.3 test-set monitoring | FAIL | PASS | Stated in `results.md` §7 and `evaluation.md` §10; checked against configs (`val==test` via `30_render_test.py:127-137`, eval every 1000/100 steps, `save_only_latest_checkpoint: true`, only step 29999). "No selection" is procedural, not mechanically provable. No new causal/significance wording. |
| 4.1 depth bullet | FAIL | PASS | Recomputed: \|B1−B0\| > \|B0b−B0\| for L1 (0.0817 vs 0.0028), AbsRel (0.0407 vs 0.0012), RMSE (0.1454 vs 0.0162), δ<1.25 (0.0628 vs 0.0012), median rendered depth (0.0321 vs 0.0046); median GT depth 1.6795 and valid fraction unchanged. |
| 4.2 provenance sentence | FAIL | PASS (after nit) | All listed other sources are genuine. Nit "Every number" → "Every numeric value" applied. |
| 3 doc nits (`data.md:107`, `results.md:42`) | WARN | PASS | Path note correct (M0/B0/B0b `splatfacto`, B1 smoke/B1 `splatfacto-depth-wp1`); valid-pixel definition matches `tum_lib.py:539-571`. |

New findings of the re-audit, all small wording items, fixed afterwards (not re-read by Codex): `data.md:118-120` "any change of the poses changes the scale" → "a change … can change"; `results.md:14-15` "smoke runs are not reported" → "excluded from the main result tables"; `EXPERIMENT_RESULTS.md:5` "内容相同" → "内容对应…以英文版为准", `:56` "大" → "绝对值…大", and the Chinese valid-pixel definition completed. `results_check.py` 29/29 PASS and 9/9 negative tests fail as expected after these edits.

Unchanged WARNs: checker weaknesses (no depth/render reports, sign stripping, negative tests do not assert), key-name-only T1 whitelist, weak/circular unit tests, CONVERT_MANIFEST.json and raw bytes not mirrored, test-set monitoring in training (now disclosed, not removed).

**Overall verdict after re-audit: WARN** (all FAILs resolved; WARNs remain; the last small wording edits were not re-read by the reviewer).

## Checks (user checklist 1–8, original audit)

### 1. Split & leakage: WARN
- Canonical split 249 = 217 train + 32 test, intersection 0 (`outputs/SPLIT_fr3_long_office_household_A.txt:4-7`).
- All 6 runs (M0a_dataparser, M0_smoke, B0_A, B0b_A, B1_smoke, B1_A): train 217 / test 32, missing/extra/positional differences 0/0/0 (`train.log:250` (B1: 252), `render_export.json:72`); same 32-name order in every `names.txt`, 15 `render_export*.json`, all `depth_metrics.json`, 10 `per_view.json`.
- Init PLY filters `split=="train"` (`10_tum_to_ns.py:177-183`, `tum_lib.py:327-345`; `run_meta B0_A:989-993`: 217 unique sources, test intersection empty). Depth evaluation reads only the 32 test names and asserts ordered equality with test and disjointness from train (`40_depth_metrics.py:37-58,75-88`). B1 depth loss only while `self.training` (`depth_model.py:49-55`); optimizer indices are the 217 train frames.
- WARN 1: test == validation and monitored during training: per run 299 single-view and 29 full-32 evaluations (`B1_A config.yml:222-226`; `train.log:265-267`). Only the latest checkpoint kept and no metric-based selection is evident, so this is test peeking, not gradient leakage.
- WARN 2: `DepthDatasetWP1` guard checks only count/existence, not membership (`depth_dataset.py:20-31`); membership safety rests on the dataparser split.
- `eval_*.csv` have no frame names; `dataparser_transforms.json` has no membership, so name evidence comes from names.txt/render_export/per_view.

### 2. GT authenticity: WARN
- GT is a byte copy: `shutil.copyfile` + sha256 per file, all required (`30_render_test.py:159-205`); 32/32 `gt_sha256_equals_manifest=true` per main run, 480/480 across main/identity/small reports. Exhaustive, not a sample. DATA_MANIFEST covers all 5,098 files; all 32 test RGB and 32 depth paths present.
- Depth GT read directly from the source PNG, /5000, not via `DepthDatasetWP1` (`40_depth_metrics.py:50-58`).
- WARN: `CONVERT_MANIFEST.json` (remote `/home/ryan/ws/vamr/wp1/data/tum_ns/fr3_long_office_household_s10/`, sha256 `80fdf228…c186` in `run_meta B0_A:68-80`) and the PNG bytes are not in `remote-mirror`; the 32/32 booleans cannot be re-hashed locally. TUM provides no official checksum (`DATA_MANIFEST.json:64`).

### 3. Depth units & conversion: WARN
- Code, docs and all 5 configs agree: uint16/5000 = m, `depth-unit-scale-factor 0.0002`, rendered depth ÷ dataparser scale 0.3719864320820986 (byte-identical transforms), range inclusive [0.1, 5.0], alpha<0.5 excluded, finite prediction required, valid fraction = valid/all pixels (`tum_lib.py:24,539,568,607`; `30_render_test.py:121,182`). 160 per-frame records recomputed OK. M0a real-PNG witness ratio ≈1 (error ≤7.6e-8) and the deliberate 0.001 control fails.
- Doc nits: `data.md:107` hardcodes `splatfacto/run/` (B1 uses `splatfacto-depth-wp1`); `results.md:42` omits "finite prediction" and the all-pixel denominator.
- Tests: metric/mask tests are genuine literal known-answer (`test_offline.py:227,437`). Weak/circular: D04 same constant for encode/decode (161,177); T2 oracle reuses production resize (370); T7 invariants only (445); aggregation test does not assert valid-fraction fields (248). No file-backed test covers both PNG /5000 and render /scale. Test logs carry no commit/script hash. `depth_m/*.npy`, alpha arrays and raw PNGs are not mirrored (no full numeric replay).

### 4. Number provenance: FAIL
All empirical cells (quality, depth, cost, ns-eval, differences, ratios, C13/C16/C17) were recomputed by the reviewer from the three `summary.json` and depth/render reports and match within rounding (e.g. PSNR 23.349/23.309/23.316; B1−B0 PSNR −0.0332; wall +41.81 s = 7.94 % → "+7.9 %"; Gaussians +537/+8657). Rounding-sensitive, not failures: 528.15→528.1, 1.55→1.5.
- **FAIL 4.1** `remote-mirror/docs/results.md:65` — "every depth difference … is larger" is false: median-GT difference is 0 and valid-fraction changes are 0. Fix: restrict to L1, AbsRel, RMSE, δ<1.25 and median rendered depth.
- **FAIL 4.2** `remote-mirror/docs/results.md:10` and `refine-logs/EXPERIMENT_RESULTS.md:7` — "every number comes only from the three summaries" is false (date from depth_metrics; dimensions from render_export; versions/constants from run_meta, config.yml, collect_run.py, tum_lib.py). Fix: scope to the empirical tables and list the other sources.
- Traceability gaps (WARN): "0.5 px" threshold has only a cross-doc claim (`data.md:47`), no local raw evidence; C17 is only a precomputed summary leaf.
- Checker (`scripts/results_check.py`, `RESULTS_CHECK.json`, 29 PASS): real partial recomputation, not an echo, but it never reads `depth_metrics.json`/`render_export.json`, strips signs, allows ×100 and arbitrary cross-run differences (`results_check.py:54,109`), compares table lines as a set (118), stores no hashes; negative tests (`results_check_negative_tests.sh:9`) never assert failure. That is why 4.1 was missed. Treat "29/29 PASS" as weaker evidence than documented.

### 5. B1 vs B0 single change: WARN
- Full config diff B0→B1 = exactly: `experiment_name`, `method_name`, datamanager `_target` (→ `FullImageDatamanager[DepthDatasetWP1]`), model type/`_target` (→ `SplatfactoDepthModel`), `depth_lambda` (absent → 0.2), `output_depth_during_training` (false → true). B0 vs B0b differs only in `experiment_name`. Real-run enforcement in `collect_run.py:88,606,927`; `B1_A summary.json:156` `config_diff_ok=true`.
- WARN: T1 is a key-name whitelist, not key→value; the concrete `datamanager_target` and model `_target` values are not pinned (`collect_run.py:642`). Offline T1 tests a generated plugin config, not the run files (`test_offline.py:330`).
- G1: B1 step-0 main_loss 0.2297825962305069 vs B0 0.2297826, |Δ| = 3.77e-9 ≤ 1e-6 (`summary.json:166`; raw TB values equal in `run_meta` B1:682 / B0:665). Depth term present at step 0 (0.2297826 + 0.004204329 ≈ train_loss 0.2339869). WARN: the formal comparison uses full-precision B1 against the rounded B0 CSV value; `train.log` has no main_loss, so it gives no independent evidence.
- B0 (14:15:26–14:26:59) and B0b (14:52:04–15:03:37) ran with `plugin_installed:false`; the plugin was installed 15:29:28–15:29:29 (≥25 min after B0b). pip freeze diff adds only the plugin line (`16_pip_freeze_after.txt:125`).

### 6. Revision honesty: PASS
- R1 is disclosed as made after seeing real D04 numbers (`EXPERIMENT_PLAN.md:301-305`; `EXPERIMENT_RESULTS.md:121`; tracker:15; `PROGRESS_LOG.md:85-101`). Original D04 failure 2026-11-24 16:24; R1 draft still failing 16:39; final R1 pass 2026-11-28.
- R2 predates every B1 run: R2 plugin test 15:33:02 vs B1_smoke start 15:48:57 and B1_A 15:53:31 (`PLAN.md:328-330`; `PROGRESS_LOG.md:180-184`). Plan/tracker/results give the date only; the timestamped test log establishes the order.
- The "no check directly proves the two frames coincide within 2 cm" limitation is present in `docs/data.md:191-193` and `docs/results.md:140-145`.

### 7. Scope wording: FAIL
- No causal B1−B0 attribution; no "significant/better/superior/robust/comprehensive" positive claims; B1−B0 is explicitly "described only" (`results.md:69-71`; `EXPERIMENT_RESULTS.md:11`). ε is correctly stated as not a variance or confidence interval (`results.md:27`, `evaluation.md:153-158`). Single sequence/split/seed stated (`results.md:136`, `evaluation.md:177`).
- **FAIL 7.1** ε called "噪声底" (noise floor): `EXPERIMENT_PLAN.md:23,28,34`, `EXPERIMENT_TRACKER.md:19`. One same-seed rerun cannot establish a noise floor. Fix: "一次同 seed 重跑所观察到的差；不是 noise floor、方差、置信区间或显著性阈值".
- **FAIL 7.2** `EXPERIMENT_PLAN.md:28` "用它判断退化是否显著" contradicts `PLAN.md:215` ("不写显著性"). Fix: "可描述差值比这一次重跑差更大或更小，但不得据此推断显著性".
- **FAIL 7.3** Test-set monitoring is not stated as a limitation in results/evaluation docs. Fix: add "`val_filenames` equals `test_filenames`, all 32 test views were evaluated every 1,000 training steps; not used for checkpoint/model/hyperparameter selection, but the test split was monitored, not untouched."

### 8. Data & env integrity: WARN
- All 5 runs: data digest before = after = manifest `bd0f1de4…a1b8` (5,098 files; recomputed from the manifest), snapshot diff empty; nerfstudio at `6b60855003011b2ca23c2fe3f8e2ca6314c69924` (matches CLAUDE.md:28 and PLAN.md:101), porcelain clean before/after; pip freeze = lock for M0/B0/B0b, +plugin only for B1; guard before/after identical; `03_verify` OK.
- WARN: only 4 of the 5,098 raw files are mirrored (cannot rehash the rest); per-run directories keep freeze hashes and empty porcelain, not full `pip freeze` or explicit `git diff` artifacts.

## Generic checks A–F
- **A Ground-truth provenance: PASS** — GT from dataset PNGs, byte copy, depth from source PNG (see 2). Not locally re-hashable (WARN above).
- **B Score normalization: PASS** — no metric is divided by a prediction statistic; the only normalizations are the fixed unit conversions in 3. (No reviewer finding to the contrary.)
- **C Result existence & numbers: FAIL** — numbers match (4), but 4.1 and 4.2 are false statements; tracker statuses consistent with summaries.
- **D Dead code: WARN** — no dead metric function reported; the result checker and some tests are weak (see 3, 4).
- **E Scope: WARN** — single sequence/split/seed stated correctly; "noise floor"/significance wording (7) and unstated test monitoring exceed the evidence.
- **F Evaluation type: real_gt** (TUM sensor depth + RGB test frames; depth GT is sensor depth, which has its own noise and holes, handled by the valid mask).

## Action Items
1. Fix `results.md:65` (4.1) and `results.md:10` + `EXPERIMENT_RESULTS.md:7` (4.2).
2. Replace "噪声底" and the significance sentence in PLAN/TRACKER (7.1, 7.2); add the test-monitoring limitation to results.md and evaluation.md (7.3). Also fix `data.md:107` and `results.md:42` (3).
3. Mirror `CONVERT_MANIFEST.json` and per-file source/destination sha256 (or the raw tree) so the 32/32 GT hashes can be re-verified locally (2, 8).
4. Harden checks: pin T1 values (5a); compare G1 against full-precision B0 TB value (5b); make the results checker bind keys/signs, cross-check depth/render reports and assert failures in negative tests (4); add one end-to-end known-answer depth test (3).
5. After the wording fixes, rebuild the Chinese site translation (headings/numbers check) per root CLAUDE.md.

## Claim Impact
- B0/B0b/B1 quality and depth numbers: **supported** as single-seed, single-sequence, single-split measurements.
- B1−B0 differences: **supported as description only**; any causal or significance reading is unsupported (as the docs already say).
- ε (B0b−B0): **needs qualifier** — one same-seed rerun, not a noise floor or variance.
- "Held-out test views": **needs qualifier** — monitored every 1,000 steps (no selection).
- "All numbers from three summaries" and "every depth difference larger": **unsupported** until fixed.

## Addendum 2026-11-29: audit of the figure section (results.md §8, added after this audit)

**Auditor**: Codex (gpt-5.6-sol, xhigh, read-only), thread `01a2276b-…`; the executor passed only paths and a
checklist and fixed the findings in between. Scope: remote `docs/results.md` §8 and `docs/figures/`, local
`figures/` (scripts, `FIGURES.md`, pulled data), `scripts/results_check.py` and its negative tests.

| Round | Verdict | Findings |
|---|---|---|
| 1 | FAIL | Figure 4 caption false: "the nvidia-smi samples lie above torch's reserved maximum" (B0: 742 of 1053 samples below it); §8 provenance sentence overstated (some caption facts hardcoded in the scripts); the checker trusted `figure_numbers.json` without recomputing it; `FIGURES.md` claimed a caption check that did not exist; the negative-test script only printed results. All caption numbers recomputed by the reviewer matched, incl. rounding; §1–§7 unchanged vs. `170eb7f`. |
| 2 | FAIL | Figure 4 wording now true; R1c independent but exempted the four image-derived values (only their input hashes checked), no exact key set, NaN not rejected; Fig. 4 source list incomplete. |
| 3 | FAIL | R6 kept captions in a dict (duplicate or "Figure 10" passed). Everything else PASS, incl. the image-derived recomputation (99th percentile identical to `np.nanpercentile`, difference 0.0). |
| 4 | **WARN** | No FAIL. One parser nit (unescaped `.` in the `Fig.` caption marker), fixed afterwards (`re.escape`), not re-read by the reviewer. |

Fixes: Figure 4 caption rewritten (peaks above the dashed line, samples on both sides with the counts); §8 intro now
separates measured numbers from display choices; caption constants read from `config.yml` / `run_meta.json` /
`names.txt` / the log cadence; new `scripts/figure_numbers_ref.py` recomputes every value of
`figures/data/figure_numbers.json` independently (stdlib for JSON/CSV, numpy + Pillow for the four image-derived
values); `results_check.py` R1b (figure numbers allowed only in §8), R1c (exact figure and key sets, finite, equal to
the recomputation; sha256 of all 27 pulled files) and R6 (§8 captions exactly Figure 1–4 in order, identical in
`FIGURES.md`); the negative-test script now exits 1 unless every mutation fails with the expected sections.
Result: `RESULTS_CHECK.json` 37/37 PASS; `RESULTS_CHECK_NEGATIVE_TESTS.txt` 20/20 mutations caught (8 new).

**Figure-section verdict: WARN → all findings fixed.** The rest of this report (verdict WARN) is unchanged.
