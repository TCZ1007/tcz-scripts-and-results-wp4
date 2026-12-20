# Experiment Audit — WP2 pose jitter (s10)

Dates 2026-12-01/02. Chunked Codex audit (`.claude/skills/aris-orchestrator/references/chunked-audit.md`), one thread per item, model gpt-5.6-sol, sandbox read-only, approval never, cwd `wp2-pose-jitter`. Analysis study on the WP1 B0 baseline, not a new method; repeats = independent noise draws, training seed fixed. Every finding was verified by the executor before acting; prompts, raw answers, threadIds and scope sha256 are in `refine-logs/audit/20261201_<item>[_reN].md`.

**Overall verdict: WARN** (worst current item; first round FAIL). No ERROR remains (the one quota error on A4-5 was retried successfully). Residual WARN: A5, A10 — reasons below (A8 PASS after the 2026-12-02 sync).

**Effect on claims: none.** No fix changed a number, the run set, ℓ_tol, the abrupt-drop verdict, a frozen definition or the protocol; nothing was retrained or re-evaluated.

**Pending-tool list: done (2026-12-02).** The host was back; the two English sentences were applied on the remote `docs/results.md` (A4-1, A4-5; backup `logs/s10/results.md.pre_s10b`, edit script `logs/s10/s10b_edit_results.py`, diff = lines 25 and 360-363 only; sha256 a7441e98… → 7a38e086…), the workspace was synced, the checks rerun (103/103, 106/106, negatives 51/51 + 20/20, NOT-CAUGHT 0, all 243 + 105 JSON hashes match the current files) and the `04_guard_check.sh` fix confirmed in the mirror. EN and ZH agree again. Re-audits A4-1 re3, A4-5 re3, A7-1 re2, A8 re2: all PASS.

## Items

| item | first round | current | basis (one line) | conclusion files |
|---|---|---|---|---|
| A1 | FAIL | PASS | R10 makes the run-level split/leakage evidence explicit for all 43 runs (incl. none missing/extra); re3 PASS. | `20261201_A1.md`, `20261201_A1_re1.md`, `20261201_A1_re2.md`, `20261201_A1_re3.md` |
| A2 | WARN | PASS | R10 closes the vacuity risk for the recorded results; re2 PASS. | `20261201_A2.md`, `20261201_A2_re1.md`, `20261201_A2_re2.md` |
| A3 | PASS | PASS | Noise definition, units, CRN seeds, d_px, offline tests match plan §2. | `20261201_A3.md` |
| A4-1 | PASS | PASS | §1 E0-vs-B0 config sentence now lists the run name too (ZH and EN); re3 PASS (EN checked against C06). | `20261201_A4-1.md`, `20261201_A4-1_re1.md`, `20261201_A4-1_re2.md`, `20261201_A4-1_re3.md` |
| A4-2 | PASS | PASS | §3 unchanged except the definition label; re1 PASS. | `20261201_A4-2.md`, `20261201_A4-2_re1.md` |
| A4-3 | PASS | PASS | §4 byte-identical; re1 PASS. | `20261201_A4-3.md`, `20261201_A4-3_re1.md` |
| A4-4 | WARN | PASS | Slopes/verdict recomputed exactly; "verbatim" label inaccurate -> translated + missing clauses restored (EN), "转述" (ZH). re2 PASS. | `20261201_A4-4.md`, `20261201_A4-4_re1.md`, `20261201_A4-4_re2.md` |
| A4-5 | WARN | PASS | §7 fixed-view bullet: positions of the INIT yellow areas were wrong (verified per quadrant) → corrected (ZH and EN); re3 PASS (EN checked against the PNGs). | `20261201_A4-5.md`, `20261201_A4-5_re1.md`, `20261201_A4-5_re1_retry.md`, `20261201_A4-5_re2.md`, `20261201_A4-5_re3.md` |
| A4-6 | WARN | PASS | §8 numbers correct; disclosure of partial 091132 log + "queue wall time" wording added. re1 PASS. | `20261201_A4-6.md`, `20261201_A4-6_re1.md` |
| A4-7 | WARN | PASS | "lowest-PSNR view of B0" false (index 8 is lowest of 32) -> "of the three fixed views". re1 PASS. | `20261201_A4-7.md`, `20261201_A4-7_re1.md` |
| A5 | WARN | WARN | Residual WARN: no per-run script hashes in run_meta (not back-filled); mtimes + sha256 in audit/s10_script_provenance.json corroborate identical code except S05-1; §1 config sentence fixed. | `20261201_A5.md`, `20261201_A5_re1.md` |
| A6 | PASS | PASS | Frozen plan = snapshot; S10 entries are audit fixes, not revisions; re1 PASS. | `20261201_A6.md`, `20261201_A6_re1.md` |
| A7-1 | FAIL | PASS | Round 1 FAIL: "did not change the baseline" and cross-family "more scattered" -> reworded. re1 PASS; re2 PASS on the two EN passages applied 2026-12-02. | `20261201_A7-1.md`, `20261201_A7-1_re1.md`, `20261201_A7-1_re2.md` |
| A7-2 | WARN | PASS | Later ZH edits (lines 13, 281, 111, 178) checked; re2 PASS. | `20261201_A7-2.md`, `20261201_A7-2_re1.md`, `20261201_A7-2_re2.md` |
| A8 | WARN | PASS | 04_guard_check.sh line 33 exits 3 on mismatch (only changed line vs backup), confirmed in the mirror after sync; s01 use printed GUARD OK. re2 PASS. | `20261201_A8.md`, `20261201_A8_re1.md`, `20261201_A8_re2.md` |
| A9-1 | WARN | PASS | figure_asserts A0 enforces raw B0 = e0_vs_b0.json = figure_numbers.json; re1 PASS. | `20261201_A9-1.md`, `20261201_A9-1_re1.md` |
| A9-2 | WARN | PASS | Caption now includes non-finite rendered depth; re1 PASS. | `20261201_A9-2.md`, `20261201_A9-2_re1.md` |
| A9-3 | WARN | PASS | Caption now says INIT runs are not plotted; re1 PASS. | `20261201_A9-3.md`, `20261201_A9-3_re1.md` |
| A9-4 | PASS | PASS | Caption unchanged; new non-empty label assertion; re1 PASS. | `20261201_A9-4.md`, `20261201_A9-4_re1.md` |
| A10 | WARN | WARN | Residual WARN (accepted by reviewer): context-free prose-number matching; no raster check of Figures 1/3/4. All other fixes resolved (re3). | `20261201_A10.md`, `20261201_A10_re1.md`, `20261201_A10_re2.md`, `20261201_A10_re3.md` |

## Verification of the round-1 findings (executor)

- A1 FAIL: Codex saw only 10_make_condition / 11_check_condition / 30_render_test. In `collect_run.py` C03/C11 already require names = WP1 split and `pose_transform_is_none`; `40_depth_metrics.py` hashes every GT depth PNG; C18 covers the non-INIT PLY provenance; P01 requires 32 test frames. Valid residue: no single check over all runs → new R10. Remote pipeline scripts were not changed (provenance; mtimes of 10/11/12/20/30/40/50/ns_runpy/tum_lib/wp2_noise all before the first training run 02:16:33, collect_run.py 02:56 = S05-1).
- A4-7: confirmed wrong — lowest B0 PSNR of all 32 test views is index 8 (19.681 dB), V-near index 12 is 20.405 dB.
- A4-5: §7 numbers all confirmed; the open point is only that the fixed-view PNGs were outside the round-1 scope (A4-7 spot-checked PNGs and supported the §6 descriptions).
- A5: remote script mtimes recorded above stand in for per-script hashes in run_meta (not added: would rewrite run records).
- A8: `04_guard_check.sh` `diff && echo` flaw confirmed; its only use (s01) printed "GUARD OK after verify"; queue guards use `05_guard_now.sh`, which exits 3.
- All other findings confirmed as stated.

## Fixes applied (DECISIONS S10-1…S10-3)

- Wording/captions in remote `docs/results.md` (edited on the remote, backup `logs/s10/results.md.pre_s10`, synced) and `refine-logs/EXPERIMENT_RESULTS.md`: §1 E0 vs B0 config (C06), §2 tolerance sentence, §3.2/§5 definition labels + restored §7.2 clauses, §6 E0 bullet and `trn_16cm_d0` description, §8 queue-time wording and partial-log disclosure, Figure 2 invalid pixels, Figure 3 no INIT runs, ZH header.
- `scripts/results_check.py`: R1d, R10 (run integrity, 43 runs), non-vacuous R1/R7, sha256 of scripts and inputs in the JSON. `scripts/figure_asserts.py`: A0 (B0 = raw WP1 summary), non-empty geometry, sha256 in the JSON. Negative tests: +13 (results_check), +5 (figure_asserts).
- Remote `scripts/04_guard_check.sh`: explicit exit 3 on fingerprint mismatch (backup `logs/s10/04_guard_check.sh.pre_s10`).

## Required / Optional fixes

- Required, open: none found by verification; the re-audit of the pending items must still confirm this.
- Optional, not done (reasons in DECISIONS S10-1/S10-2): repeat the n = 1 caveat in §9; context-sensitive prose number matching; raster checks of Figures 1/3/4; per-script hashes in run_meta; complete 091132 queue log in the mirror (105 MB); extra raw-PNG /5000 offline test (A3).
- A4-5 (re-audit): positions of the INIT L_hi yellow areas confirmed wrong by per-quadrant yellow fractions of the V-mid depth-error PNGs (TL/TR/BL/BR): rot_1deg_d0 0.378/0.146/0.259/0.121 vs init 0.411/0.104/0.273/0.128; trn_4cm_d0 0.484/0.143/0.187/0.099 vs init 0.453/0.125/0.274/0.103.
- A4-1 (re-audit): C06 diff keys in `E0/run_meta.json` include `experiment_name` — confirmed.
- A10 (re-audit): stale `RESULTS_CHECK.json` hash of the ZH doc confirmed (doc edited after the JSON was written) — regenerated; R10 enumeration over the canonical set confirmed — fixed.

## Fixes applied (DECISIONS S10-1…S10-4)

- Wording/captions in remote `docs/results.md` (edited on the remote, backup `logs/s10/results.md.pre_s10`, synced) and `refine-logs/EXPERIMENT_RESULTS.md`: §1 E0 vs B0 config (C06), §2 tolerance sentence, §3.2/§5 definition labels + restored §7.2 clauses (ZH "转述"), §6 E0 bullet and `trn_16cm_d0` description, §8 queue-time wording and partial-log disclosure, Figure 2 invalid pixels, Figure 3 no INIT runs, ZH header. Re-audit fixes in ZH only so far: §1 "run name" (A4-1), §7 fixed-view bullet (A4-5).
- `scripts/results_check.py`: R1d, R10 (run integrity, 43 runs, none missing/extra), non-vacuous R1/R7, sha256 of scripts and inputs. `scripts/figure_asserts.py`: A0 (B0 = raw WP1 summary), non-empty geometry, sha256 of scripts and every input read. Negative tests: results_check 31 → 51 mutations, figure_asserts 15 → 20.
- Remote `scripts/04_guard_check.sh`: explicit exit 3 on fingerprint mismatch (backup `logs/s10/04_guard_check.sh.pre_s10`). `refine-logs/audit/s10_script_provenance.json` (A5 optional).

## Checks after all fixes

- `RESULTS_CHECK.json` ALL PASS (103 checks); `FIGURE_ASSERTS.json` ALL PASS (106); `RESULTS_CHECK_NEGATIVE_TESTS.txt` 51/51 caught + control, `FIGURE_ASSERTS_NEGATIVE_TESTS.txt` 20/20 caught + control, NOT-CAUGHT 0 in both. JSON hashes match the current files (A10 re3).

## Required / Optional fixes

- Required, open: none (pending-tool items done 2026-12-02).
- Residual WARN (reasons): A5 — per-run script hashes were not recorded at run time and are not back-filled (would rewrite run records); mtimes + sha256 corroborate. A10 — context-free prose-number matching (tables are pinned verbatim by R2) and no raster check of Figures 1/3/4 (manifest read back from the artists + PNG sha256); reviewer accepted both as documented WARN.
- Optional, not done: A7-1 re2 "slightly more … area than the corresponding clean map" (the bullet already compares INIT with clean; ZH would need the same change; S10-5); §9 repeat of the n = 1 caveat; reading B0 directly in `90_figures.py` (would need a redraw); self-contained Figure 3 marker legend; raw-PNG /5000 offline test (A3); complete 091132 queue log in the mirror (105 MB).

## Re-audit

| item | previous → now | basis |
|---|---|---|
| A1 | FAIL → WARN (re1) | all three fixes resolved via R10; only open point = negative-test transcript read while being regenerated (now complete) |
| A7-1 | FAIL → PASS (re1) | both wording fixes resolved, no new problems |
| A7-2 | WARN → PASS (re1) | both fixes resolved, ZH faithful to EN |
| A2 | WARN → PASS (re1) | R10 closes vacuity for the recorded results |
| A4-4 | WARN → WARN (re1) → PASS (re2) | EN fixed in re1; ZH "译文" → "转述" in re2 |
| A4-6 | WARN → PASS (re1) | disclosure + wording correct against queue files |
| A4-7 | WARN → PASS (re1) | new sentence true; `trn_16cm_d0` description matches the PNGs |
| A4-5 | WARN → ERROR (re1) | Codex usage limit; audit stopped |

### Re-audit (continued, 2026-12-01/02; original threads lost after an MCP restart → new threads with the previous conclusion file, chunked-audit §4.3)

| item | previous → now | basis |
|---|---|---|
| A1 | WARN (re1) → PASS (re2) → PASS (re3) | transcript complete; re3 after the R10 directory-set addition |
| A2 | PASS (re1) → PASS (re2) | R10 guarantees intact after the R10 addition |
| A4-5 | ERROR (re1, quota) → WARN (re1 retry) → PASS (re2) | positions corrected (ZH now, EN pending tool) |
| A4-1 | PASS → WARN (re1) → PASS (re2) | "run name" added (ZH now, EN pending tool) |
| A4-2 | PASS → PASS (re1) | §3 unchanged except label |
| A4-3 | PASS → PASS (re1) | §4 byte-identical |
| A5 | WARN → WARN (re1) | residual: no per-run script hashes; mtime/sha evidence accepted |
| A6 | PASS → PASS (re1) | plan = snapshot; no revision |
| A7-2 | PASS (re1) → PASS (re2) | later ZH edits checked |
| A8 | WARN → WARN (re1) | fix on the remote, confirm after sync |
| A9-1 | WARN → PASS (re1) | A0 + R1c provenance chain |
| A9-2 | WARN → PASS (re1) | caption fixed |
| A9-3 | WARN → PASS (re1) | caption fixed |
| A9-4 | PASS → PASS (re1) | caption unchanged; label assertion non-vacuous |
| A10 | WARN → WARN (re1) → FAIL (re2) → WARN (re3) | hashes complete, JSON current, all controls added incl. missing/extra run; only accepted residuals |

Later changes covered inside other items (no separate re-run): the ZH edits of A4-1/A4-5 are in A4-1 re2, A4-5 re2 and A7-2 re2 (A4-4 and A4-7 sections untouched); the `figure_asserts.py` JSON-hash change after A9-1/A9-4 re1 is audited in A10 re2/re3. A3 needs no re-audit (scope unchanged).

### Re-audit after the tool host came back (2026-12-02, new threads, gpt-5.6-sol)

| item | previous → now | basis |
|---|---|---|
| A8 | WARN (re1) → PASS (re2) | mirror line 33 = fix, backup = old line, only change; s01 log GUARD OK |
| A4-1 | PASS (re2) → PASS (re3) | EN line 25 matches C06 (`experiment_name`, data path, 4 normalization fields) and ZH line 13 |
| A4-5 | PASS (re2) → PASS (re3) | EN lines 360-363 match ZH line 281 and the four V-mid PNGs |
| A7-1 | PASS (re1) → PASS (re2) | the two changed EN passages add no causal/evaluative/statistical/cross-family wording |

The English doc's sha256 changed for every item that has it in scope, but the diff against the backup is lines 25 (§1) and 360-363 (§7) only, so A4-2, A4-3, A4-6, A4-7, A5, A6 and A9-2…A9-4 (other sections or captions) were not re-run (DECISIONS S10-5). A10: the regenerated JSONs were checked by the executor (all hashes match the current files).
