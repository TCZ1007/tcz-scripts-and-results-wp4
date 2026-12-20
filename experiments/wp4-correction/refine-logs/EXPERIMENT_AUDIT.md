# Experiment audit — WP4 round 1 (s08)

Date: 2026-12-14 (CET). Auditor: Codex `gpt-5.6-sol`, read-only, approval `never`, effort `high`; one thread per item (chunked audit, items A1–A12 of `refine-logs/orchestration/s08_brief.md`). Each result file holds the threadId, the verbatim prompt and answer, and the scope sha256[:12]. Built by `scripts/s08_audit_summary.py`.

**Overall verdict: WARN** (worst final item verdict; first round: FAIL). ERROR items: none.

## Items

| item | first round | final | one-line reason | result files |
|---|---|---|---|---|
| A1 | PASS | PASS | plan executed as planned (240/240 runs); optional: §1 timing mixed s03 and s04 | `20261213_A1.md`, `20261213_A1_re1.md`, `20261213_A1_re2.md` |
| A2 | FAIL | PASS | unmanifested formal/__pycache__ in the deployed bundle on tool | `20261213_A2.md`, `20261213_A2_re1.md`, `20261213_A2_re2.md` |
| A3 | WARN | PASS | controls valid; s03_report.md:105 says k1 handles host noise (overstated) | `20261213_A3.md`, `20261213_A3_re1.md`, `20261213_A3_re2.md` |
| A4 | WARN | PASS | no evaluator/bundle hash recorded per evaluation | `20261213_A4.md`, `20261213_A4_re1.md`, `20261213_A4_re2.md` |
| A5 | WARN | PASS | tto optimises the pose only, the setup says pose (and gain); tto lr not documented | `20261213_A5.md`, `20261213_A5_re1.md`, `20261213_A5_re2.md` |
| A6 | WARN | PASS | operational choices of judge() undocumented | `20261213_A6.md`, `20261213_A6_re1.md`, `20261213_A6_re2.md` |
| A7-1 | PASS | PASS | numbers of §2/§2.1 trace to the reports | `20261213_A7-1.md`, `20261213_A7-1_re1.md`, `20261213_A7-1_re2.md` |
| A7-2 | PASS | PASS | numbers of §2.2 trace to the reports | `20261213_A7-2.md`, `20261213_A7-2_re1.md` |
| A7-3 | PASS | PASS | numbers of §2.3 trace to the reports; optional: v2 = k0+k1 in 15/17 cells | `20261213_A7-3.md`, `20261213_A7-3_re1.md` |
| A7-4 | PASS | PASS | numbers of §3 trace to the run files | `20261213_A7-4.md`, `20261213_A7-4_re1.md` |
| A7-5 | PASS | PASS | numbers of §4 trace to the reports | `20261213_A7-5.md`, `20261213_A7-5_re1.md` |
| A7-6 | PASS | PASS | numbers of §5 trace to the reports; optional: blur wording at old line 329 | `20261213_A7-6.md`, `20261213_A7-6_re1.md` |
| A7-7 | WARN | WARN | 'sharpest third' is a camera-speed proxy; PSNR conclusions are scene means | `20261213_A7-7.md`, `20261213_A7-7_re1.md`, `20261213_A7-7_re2.md` |
| A7-8 | WARN | PASS | 1.92× compares unmatched run sets; matched ratio is 1.95× | `20261213_A7-8.md`, `20261213_A7-8_re1.md`, `20261213_A7-8_re2.md`, `20261213_A7-8_re3.md` |
| A7-9 | WARN | PASS | no run evidence for so3hi lr 1e-3 | `20261213_A7-9.md`, `20261213_A7-9_re1.md`, `20261213_A7-9_re2.md` |
| A8 | WARN | PASS | 23.36 is WP2's k0 re-score, not WP2 itself; '≥1 dB cannot be host' too strong | `20261213_A8.md`, `20261213_A8_re1.md`, `20261213_A8_re2.md` |
| A9-1 | WARN | PASS | three overstatements (sharpest third, training time, host differences) | `20261213_A9-1.md`, `20261213_A9-1_re1.md`, `20261213_A9-1_re2.md`, `20261213_A9-1_re3.md` |
| A9-2 | FAIL | PASS | all 22 pairs below 0.3 dB called ties; ZH wording stronger than EN in places | `20261213_A9-2.md`, `20261213_A9-2_re1.md`, `20261213_A9-2_re2.md` |
| A10-1 | PASS | PASS | fig_winners correct | `20261213_A10-1.md`, `20261213_A10-1_re1.md`, `20261213_A10-1_re2.md` |
| A10-2 | PASS | PASS | fig_loss_vs_clean_<kind> correct | `20261213_A10-2.md`, `20261213_A10-2_re1.md` |
| A10-3 | FAIL | PASS | fig_ties: all 22 pairs presented as ties; dashed-line sentence misstates the rule | `20261213_A10-3.md`, `20261213_A10-3_re1.md`, `20261213_A10-3_re2.md` |
| A10-4 | WARN | PASS | fig_drift caption mixes the mean with the formal flag | `20261213_A10-4.md`, `20261213_A10-4_re1.md`, `20261213_A10-4_re2.md` |
| A10-5 | WARN | PASS | fig_blur caption aggregates; fr1 L6 exception; proxy | `20261213_A10-5.md`, `20261213_A10-5_re1.md`, `20261213_A10-5_re2.md` |
| A10-6 | WARN | PASS | fig_cost ratio unmatched; method subsets differ | `20261213_A10-6.md`, `20261213_A10-6_re1.md`, `20261213_A10-6_re2.md` |
| A11 | FAIL | PASS | checks trust winners.csv; negatives not mutation-specific; missing negatives; no cardinality | `20261213_A11.md`, `20261213_A11_re1.md`, `20261213_A11_re2.md`, `20261213_A11_re3.md` |
| A12 | WARN | WARN | write checks have gaps; GPU exclusivity and driver claims only partly proven | `20261213_A12.md`, `20261213_A12_re1.md`, `20261213_A12_re2.md` |

## Fixes made in s08

| item | fix |
|---|---|
| A1 | §1 line 18: s04 queue times and s03 start separated |
| A2 | read-only evidence: every .pyc compiled from a manifested source and equal to a fresh compile with the env's python 3.8 (s08_pyc_check, s08_pyc_payload); nothing removed (wp4/code not writable in s08) |
| A3 | results docs checked: they do not repeat it (past report not editable in s08) |
| A4 | read-only evidence: bundle unchanged since deploy (MANIFEST 95/95, mtimes), write check since deploy, .pyc payload check |
| A5 | §1 tto bullet: deviation stated, 200 Adam steps / lr 1e-3, not used for decisions; check reads evaluate.py defaults and asserts formal.py passes no override |
| A6 | §2: common (scene, seed) set, per-pair view mean, equal-parameter order, bootstrap not used; drift flag from the winner's worst (scene, seed); required-sentence checks |
| A7-1 | confirmation: 'not compared' defined disjointly from 'tie' (§2.1) |
| A7-6 | §5: 'at the tested L5–L6' |
| A7-7 | §6 + fig_blur: proxy defined (12 of 36, 10 of 31 views), per-scene signs disclosed, statements as means; per-scene facts and claims in the checks |
| A7-8 | §8 + fig_cost: 1.92× labelled as all-run, matched 12 cells/seeds 541 s → 1.95×; anchor in both checks; fact order fixed |
| A7-9 | §7: 104 trainings with --optimizers.camera-opt.optimizer.lr 0.001 (run_meta argv), so3 default 1e-4; lr_check in results_check |
| A8 | §10: stage-A retrain 23.514 vs WP2 k0 re-scored 23.36, 5-seed mean 23.379; ≥1 dB qualified |
| A9-1 | §6, §8, §10 reworded; §7 line 417: arm difference not attributed to the learning rate alone (so3 on va, so3hi on tool) |
| A9-2 | §2.1 rewritten (tie 7 / best wins 8 / not compared 7, rule column), §3/§4/§10 wording, EN/ZH aligned |
| A10-1 | confirmation: FIGURE_ASSERTS.json rerun on the final docs |
| A10-3 | caption and §2.1 reworded (dashed lines only a guide; rule column); claim check |
| A10-4 | captions: mean is descriptive, flag from the winner's largest (scene, seed) ΔATE, drift_yaw L3 winner so3; claim check |
| A10-5 | captions: means, fr1 L6 in both seeds, camera-speed proxy; claim checks |
| A10-6 | caption: 1.92× all-run, 1.95× matched, bars not cell-matched; anchor |
| A11 | replay of judge() for report_v2_localw, report_v2 (local), report_v1_localw; cardinality vs plan.tsv; missing WP2 point fails; expect regex per mutation (42 + 55 negatives, incl. source negatives); need() instead of assert |
| A12 | write check over the whole period since the deploy; §8/§10 GPU wording limited to the WP4 queue |

## Required fixes

None open: every FAIL was fixed and re-reviewed to PASS; every required fix inside the s08 write scope was made and re-reviewed.

## Remaining WARN and open points (with reasons)

- **A2** (PASS): removing __pycache__ left to a later authorised step
- **A3** (PASS): s03_report.md:105 wording listed for the orchestrator
- **A5** (PASS): re-scoring tto with gain optimisation is a user decision (not needed for the decisions)
- **A7-7** (WARN): two comments in the frozen analyze.py (lines 18, 115) still call the slow views least blurred; analyze.py may not be changed
- **A11** (PASS): optional: generic prose numbers still checked by membership
- **A12** (WARN): CLAUDE.md:35 (remote table: driver 'checked by the stage-A controls') is outside s08's write scope; listed for the orchestrator

## Optional fixes not made

- A10-3 / A10-4: re-draw fig_ties / fig_drift with tie classes or a 'descriptive mean' label (captions are correct; no re-draw needed).
- A11 / A10-5: replace generic prose-number membership and the two literal caption claims with semantic anchors.
- A9-1: 'clear winner' → 'rule-defined sole winner' (§2), cost headline wording (§8).
- A2 / A12: set PYTHONDONTWRITEBYTECODE for future runs; remove `wp4/code/**/__pycache__` in an authorised step.

## Re-review table

| item | round | verdict | file | scope still current |
|---|---|---|---|---|
| A1 | 1 | PASS | `20261213_A1_re1.md` | — |
| A1 | 2 | PASS | `20261213_A1_re2.md` | yes |
| A2 | 1 | WARN | `20261213_A2_re1.md` | — |
| A2 | 2 | PASS | `20261213_A2_re2.md` | yes |
| A3 | 1 | PASS | `20261213_A3_re1.md` | — |
| A3 | 2 | PASS | `20261213_A3_re2.md` | yes |
| A4 | 1 | PASS | `20261213_A4_re1.md` | — |
| A4 | 2 | PASS | `20261213_A4_re2.md` | yes |
| A5 | 1 | PASS | `20261213_A5_re1.md` | — |
| A5 | 2 | PASS | `20261213_A5_re2.md` | yes |
| A6 | 1 | PASS | `20261213_A6_re1.md` | — |
| A6 | 2 | PASS | `20261213_A6_re2.md` | yes |
| A7-1 | 1 | WARN | `20261213_A7-1_re1.md` | — |
| A7-1 | 2 | PASS | `20261213_A7-1_re2.md` | yes |
| A7-2 | 1 | PASS | `20261213_A7-2_re1.md` | yes |
| A7-3 | 1 | PASS | `20261213_A7-3_re1.md` | yes |
| A7-4 | 1 | PASS | `20261213_A7-4_re1.md` | yes |
| A7-5 | 1 | PASS | `20261213_A7-5_re1.md` | yes |
| A7-6 | 1 | PASS | `20261213_A7-6_re1.md` | yes |
| A7-7 | 1 | WARN | `20261213_A7-7_re1.md` | — |
| A7-7 | 2 | WARN | `20261213_A7-7_re2.md` | yes |
| A7-8 | 1 | WARN | `20261213_A7-8_re1.md` | — |
| A7-8 | 2 | PASS | `20261213_A7-8_re2.md` | — |
| A7-8 | 3 | PASS | `20261213_A7-8_re3.md` | yes |
| A7-9 | 1 | PASS | `20261213_A7-9_re1.md` | — |
| A7-9 | 2 | PASS | `20261213_A7-9_re2.md` | yes |
| A8 | 1 | PASS | `20261213_A8_re1.md` | — |
| A8 | 2 | PASS | `20261213_A8_re2.md` | yes |
| A9-1 | 1 | WARN | `20261213_A9-1_re1.md` | — |
| A9-1 | 2 | PASS | `20261213_A9-1_re2.md` | — |
| A9-1 | 3 | PASS | `20261213_A9-1_re3.md` | yes |
| A9-2 | 1 | PASS | `20261213_A9-2_re1.md` | — |
| A9-2 | 2 | PASS | `20261213_A9-2_re2.md` | yes |
| A10-1 | 1 | WARN | `20261213_A10-1_re1.md` | — |
| A10-1 | 2 | PASS | `20261213_A10-1_re2.md` | yes |
| A10-2 | 1 | PASS | `20261213_A10-2_re1.md` | yes |
| A10-3 | 1 | PASS | `20261213_A10-3_re1.md` | — |
| A10-3 | 2 | PASS | `20261213_A10-3_re2.md` | yes |
| A10-4 | 1 | PASS | `20261213_A10-4_re1.md` | — |
| A10-4 | 2 | PASS | `20261213_A10-4_re2.md` | yes |
| A10-5 | 1 | PASS | `20261213_A10-5_re1.md` | — |
| A10-5 | 2 | PASS | `20261213_A10-5_re2.md` | yes |
| A10-6 | 1 | PASS | `20261213_A10-6_re1.md` | — |
| A10-6 | 2 | PASS | `20261213_A10-6_re2.md` | yes |
| A11 | 1 | WARN | `20261213_A11_re1.md` | — |
| A11 | 2 | PASS | `20261213_A11_re2.md` | — |
| A11 | 3 | PASS | `20261213_A11_re3.md` | yes |
| A12 | 1 | WARN | `20261213_A12_re1.md` | — |
| A12 | 2 | WARN | `20261213_A12_re2.md` | yes |

Items without a re-review kept their first-round scope unchanged: none.

