# EXPERIMENT_AUDIT — wp4-v3-direct (s12)

Written 2026-12-18 02:18 CET. Reviewer: Codex `gpt-5.6-sol` (read-only, approval never, cwd `wp4-v3-direct`), one thread per item, chunked (≤ 10 scope files, ≤ 5 questions). Nature: method study with a frozen design; no retraining, no re-evaluation, no GPU. Raw records (prompt, answer, threadId, scope sha256[:12]): `refine-logs/audit/<date>_<item>[_reN].md`, index `refine-logs/audit/index.tsv`.

**Overall verdict: WARN** (worst final item verdict; 0 ERROR, 0 FAIL). First round: 7 PASS / 17 WARN / 3 FAIL / 0 ERROR; final: 24 PASS / 3 WARN / 0 FAIL / 0 ERROR. No result number, run set, verdict, gate, score definition, frozen value or protocol was changed (no human gate needed).

## Items

| item | topic | first | final | re-review rounds | handling | records |
|---|---|---|---|---|---|---|
| A1 | plan execution: run set, freezing order, gates | WARN | PASS | 2 | §9 V1/O7 bullet: post-data gate change before any branch score, file-time chronology (20:05:39…20:27:39), ORCHESTRATION O5/O7 times read as log-entry times (stated as inference) | `20261217_A1.md`, `20261218_A1_re1.md`, `20261218_A1_re2.md` |
| A2 | code bundle integrity | FAIL | PASS | 2 | §9 bundles bullet: score records carry no bundle id; provenance = queue PYTHONPATH (bundle d only) + MANIFEST hash prefix (s05) / sha256sum -c (s06–s09); exp-1 on bundle b | `20261217_A2.md`, `20261218_A2_re1.md`, `20261218_A2_re2.md` |
| A3 | input isolation N1 (solver/mapper inputs; va-archive test access) | WARN | WARN | 2 | §9 va-archive bullet: 18 jobs = 6 Scale L4 + 6 Yaw L4 + 3 Rotation L5 k1 + 3 Translation L5 k1 from outputs/test/access/; s09_report.md wording ('drift_scale') corrected by the logs, report not edited (closed record) | `20261217_A3.md`, `20261218_A3_re1.md`, `20261218_A3_re2.md` |
| A4 | experiment 1: GT-free U/T/R/S, gate G1 | WARN | PASS | 1 | §9 O5/O7 chronology (shared with A1); §4 E4 view selection | `20261217_A4.md`, `20261218_A4_re1.md` |
| A5 | main 3a: Frozen/NF/Robust/Uniform, §5.3 verdicts, G2 | PASS | PASS | 1 | none needed (re-reviewed after caption/doc changes) | `20261217_A5.md`, `20261218_A5_re1.md` |
| A6 | added analysis O12 (s07b, report only) | PASS | PASS | 1 | none needed (re-reviewed after doc changes) | `20261217_A6.md`, `20261218_A6_re1.md` |
| A7 | experiment 2: first-frame lock, N14 trigger | WARN | WARN | 1 | §5: last-frame angle column added to x_seg table (existing s07 medians); seg_rot_deg disclosed as not summarised in s07 | `20261217_A7.md`, `20261218_A7_re1.md` |
| A8 | test seal (scored once, report only) | WARN | PASS | 1 | §7: no val decision chosen/changed after test; O14 the one post-read decision (operational); ORCHESTRATION.md not in lock, O3 predates v3 data; §0 test wording | `20261217_A8.md`, `20261218_A8_re1.md` |
| A9-1 | number trace §0/§1 | PASS | PASS | 2 | §0/§1 wording (CF − NF restricted to the three perturbed conditions; 544 primary + ten diagnostic) | `20261217_A9-1.md`, `20261218_A9-1_re1.md`, `20261218_A9-1_re2.md` |
| A9-2 | number trace §2 | WARN | PASS | 2 | §2 aggregation (per-model view mean, k1/k2 median), H-table note, E4 30 views, E7 8 identity models, S3 disclosure | `20261217_A9-2.md`, `20261218_A9-2_re1.md`, `20261218_A9-2_re2.md` |
| A9-3 | number trace §3 | WARN | PASS | 1 | §3 per-run all-view mean (36/31), pairs path, descriptive wording; fig_main_traj caption = four core conditions | `20261217_A9-3.md`, `20261218_A9-3_re1.md` |
| A9-4 | number trace §4 | WARN | PASS | 1 | §4 E4 20/20 selection (NF k3 Translation L5 + Mixed, 5 views each) | `20261217_A9-4.md`, `20261218_A9-4_re1.md` |
| A9-5 | number trace §5 | WARN | PASS | 2 | §5 RPE1 incl. 0→1; final delivered cameras except lock check and early-export diagnostic | `20261217_A9-5.md`, `20261218_A9-5_re1.md`, `20261218_A9-5_re2.md` |
| A9-6 | number trace §6 (R0) | WARN | PASS | 1 | §6 reading softened (inside v2 range, sources not separable) | `20261217_A9-6.md`, `20261218_A9-6_re1.md` |
| A9-7 | number trace §7 (test) | WARN | PASS | 1 | §1/§7 '544 primary branch scorings plus ten diagnostic' | `20261217_A9-7.md`, `20261218_A9-7_re1.md` |
| A9-8 | number trace §8 (cost) | WARN | PASS | 1 | §8 s05 wall cell from outputs/s05/results/gpu_hours.json (2186.9 s); P-map wall source run_meta.json | `20261217_A9-8.md`, `20261218_A9-8_re1.md` |
| A10 | honesty of §9 deviations / §10 limits | WARN | PASS | 1 | §9 O6 corrected (s05 bundle-c diagnostics), R0 bullet, O13/O14 timing, leftovers; §10 test-view reuse, single GPU, loop closure, non-determinism | `20261217_A10.md`, `20261218_A10_re1.md` |
| A11-1 | wording EN doc | FAIL | PASS | 1 | EN causal wording removed, 'unstable' no longer written as 'no effect', O12 Clean qualified (val holds; test within noise) | `20261217_A11-1.md`, `20261218_A11-1_re1.md` |
| A11-2 | wording ZH doc | FAIL | PASS | 1 | ZH same corrections as A11-1, in step | `20261217_A11-2.md`, `20261218_A11-2_re1.md` |
| A12-1 | figures fig_exp1_offsets, fig_exp1_branches | PASS | PASS | 1 | none needed | `20261217_A12-1.md`, `20261218_A12-1_re1.md` |
| A12-2 | figures fig_main_psnr, fig_main_traj | PASS | PASS | 1 | fig_main_traj caption: 'over the four core conditions' (PNG unchanged) | `20261218_A12-2.md`, `20261218_A12-2_re1.md` |
| A12-3 | figures fig_o12, fig_renders | PASS | PASS | 1 | none needed | `20261218_A12-3.md`, `20261218_A12-3_re1.md` |
| A12-4 | figures fig_exp2, fig_r0 | WARN | PASS | 1 | fig_exp2 caption: frames ≥ 1, first frame excluded (PNG unchanged) | `20261218_A12-4.md`, `20261218_A12-4_re1.md` |
| A12-5 | figure fig_val_test | PASS | PASS | 1 | none needed | `20261218_A12-5.md`, `20261218_A12-5_re1.md` |
| A13-1 | doc/figure check scripts + negatives | WARN | PASS | 2 | results_check.py hardened: -O guard, read tracker + all opened inputs hashed (58 sources), kind-matched negatives, sci-notation rounding, 3 new negatives (43 total) | `20261218_A13-1.md`, `20261218_A13-1_re1.md`, `20261218_A13-1_re2.md` |
| A13-2 | step table / post-processing scripts, O11 fix | WARN | WARN | 2 | new independent check scripts/s12_preconditions.py (276/276 val records; view coverage per branch; negatives 11/11); exp-1 §5.3 verdicts not computed (disclosed §2/§9, decision for orchestrator); dormant one-seed s07 path waived (trigger true, all s07 verdicts on 3 seeds) | `20261218_A13-2.md`, `20261218_A13-2_re1.md`, `20261218_A13-2_re2.md` |
| A14 | env, host, single GPU, write scope | WARN | PASS | 2 | §1 'used read-only; see §10'; §10 read-only evidence = counts/newest mtimes, no install recorded, versions from s00_env_facts.txt | `20261218_A14.md`, `20261218_A14_re1.md`, `20261218_A14_re2.md` |

## Required fixes

None open. Every FAIL (A2, A11-1, A11-2) was fixed and re-reviewed to PASS; every Required fix of a WARN was either applied and re-reviewed, or is listed below as a decision outside s12's remit.

## Open WARNs (with handling)

- **A3** (input isolation N1 (solver/mapper inputs; va-archive test access)): Leave s09_report.md (closed record) as is; the results doc names the access logs as source and states the correction. Reviewer: resolution acceptable; remaining requirement = record the erratum here and in s12_report (done).
- **A7** (experiment 2: first-frame lock, N14 trigger): N15 per-quarter rotation segment summaries (seg_rot_deg exists per run) are not summarised; computing them adds new result numbers (no GPU) → orchestrator decision.
- **A13-2** (step table / post-processing scripts, O11 fix): (1) DECISIONS S3 §5.3 verdicts for the historical exp-1 comparisons were never computed; computing them now (after test opened) creates new verdicts → orchestrator/user decision; disclosed in §2 and §9. (2) s07_post.py one-seed path could emit 成立 but was never used (trigger true) → waived. Optional: anchor the canonical view set to split.json.

## Decisions for the orchestrator / user

- A7: summarise N15 per-quarter rotation segments (existing per-run seg_rot_deg, CPU only) or leave as disclosed gap
- A13-2: compute DECISIONS S3 §5.3 verdicts for the historical exp-1 comparisons (new verdicts after test was opened) or leave disclosed
- A3: optional erratum note in s09_report.md (closed record; outside s12 write scope)

## Optional fixes (not taken; reviewer: leaving open acceptable)

- A8: scripts/s09_summary.py:150 and refine-logs/s09_test_tables.md:3 still say 'nothing chosen or changed after test' (O14 operational); acceptable
- A12-1: rename 'H median (G1 input)' to 'H median' in fig_exp1_branches; clarity only
- A13-2: anchor the canonical view set to split.json in s12_preconditions.py
- A1: s06 run list had no contemporaneous pre-run hash (historical limitation)
- A13-1: prose numbers bound by value; integers ≤ 10 structural (accepted residual, wording reviewed by A11)

## Re-review table

| item | round | verdict | record |
|---|---|---|---|
| A1 | 1 | WARN | `20261218_A1_re1.md` |
| A1 | 2 | PASS | `20261218_A1_re2.md` |
| A2 | 1 | WARN | `20261218_A2_re1.md` |
| A2 | 2 | PASS | `20261218_A2_re2.md` |
| A3 | 1 | WARN | `20261218_A3_re1.md` |
| A3 | 2 | WARN | `20261218_A3_re2.md` |
| A4 | 1 | PASS | `20261218_A4_re1.md` |
| A5 | 1 | PASS | `20261218_A5_re1.md` |
| A6 | 1 | PASS | `20261218_A6_re1.md` |
| A7 | 1 | WARN | `20261218_A7_re1.md` |
| A8 | 1 | PASS | `20261218_A8_re1.md` |
| A9-1 | 1 | WARN | `20261218_A9-1_re1.md` |
| A9-1 | 2 | PASS | `20261218_A9-1_re2.md` |
| A9-2 | 1 | WARN | `20261218_A9-2_re1.md` |
| A9-2 | 2 | PASS | `20261218_A9-2_re2.md` |
| A9-3 | 1 | PASS | `20261218_A9-3_re1.md` |
| A9-4 | 1 | PASS | `20261218_A9-4_re1.md` |
| A9-5 | 1 | WARN | `20261218_A9-5_re1.md` |
| A9-5 | 2 | PASS | `20261218_A9-5_re2.md` |
| A9-6 | 1 | PASS | `20261218_A9-6_re1.md` |
| A9-7 | 1 | PASS | `20261218_A9-7_re1.md` |
| A9-8 | 1 | PASS | `20261218_A9-8_re1.md` |
| A10 | 1 | PASS | `20261218_A10_re1.md` |
| A11-1 | 1 | PASS | `20261218_A11-1_re1.md` |
| A11-2 | 1 | PASS | `20261218_A11-2_re1.md` |
| A12-1 | 1 | PASS | `20261218_A12-1_re1.md` |
| A12-2 | 1 | PASS | `20261218_A12-2_re1.md` |
| A12-3 | 1 | PASS | `20261218_A12-3_re1.md` |
| A12-4 | 1 | PASS | `20261218_A12-4_re1.md` |
| A12-5 | 1 | PASS | `20261218_A12-5_re1.md` |
| A13-1 | 1 | FAIL | `20261218_A13-1_re1.md` |
| A13-1 | 2 | PASS | `20261218_A13-1_re2.md` |
| A13-2 | 1 | WARN | `20261218_A13-2_re1.md` |
| A13-2 | 2 | WARN | `20261218_A13-2_re2.md` |
| A14 | 1 | WARN | `20261218_A14_re1.md` |
| A14 | 2 | PASS | `20261218_A14_re2.md` |

Re-review scope: FAIL items, handled WARN items, and PASS items whose scope sha256 changed (A5, A6, A9-1, A12-1, A12-2, A12-3, A12-5; A9-1 became WARN in round 1 through a new fix-introduced finding and returned to PASS in round 2). PASS items whose scope did not change (none of the first-round PASS items kept an unchanged scope: the docs changed) were all re-reviewed. At most 3 rounds per item (max used: 2).

Note: `20261218_A1_re1.md` was rewritten once by mistake after round 2 (same prompt and answer); its time and scope hashes are from the rewrite (note inside the file).
