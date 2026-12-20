# Experiment audit — WP4 v2 pose refinement (s09)

Date: 2026-12-15/16 (CET). Auditor: Codex `gpt-5.6-sol`, sandbox read-only, approval `never`, reasoning effort `high`; one thread per item (chunked audit, items A1–A14 of `refine-logs/orchestration/s09_brief.md`; A9 split by section, A11 by language, A12 by figure). Each result file in `refine-logs/audit/` holds the threadId, the reviewer parameters, the verbatim prompt and answer, and the scope sha256[:12]; re-reviews (`_reN`) continue the same thread. Built by `scripts/s09_audit_summary.py` from `refine-logs/audit/index.tsv` (verdicts cross-checked against the files).

**Overall verdict: PASS** (worst final item verdict; first round: FAIL). ERROR items: none.

First round: 6 PASS / 17 WARN / 2 FAIL / 0 ERROR. Final: 25 PASS / 0 WARN / 0 FAIL / 0 ERROR.

No finding needed a change to a result number, run set, verdict, score definition, frozen number or protocol, or a retraining / re-evaluation: no gate. Everything changed is wording, source notes, captions, one figure label and the check scripts.

## Items

| item | topic | first round | final | first-round finding (one line) | result files |
|---|---|---|---|---|---|
| A1 | plan execution | WARN | PASS | GPU-hour total and 23.7 h budget had no stated source | `20261215_A1.md`, `20261216_A1_re1.md` |
| A2 | code bundle | WARN | PASS | one training (R0 T018) ran on bundle c; per-score bundle provenance and d→e manifest checks not disclosed | `20261215_A2.md`, `20261216_A2_re1.md`, `20261216_A2_re2.md` |
| A3 | controls / noise | WARN | PASS | controls valid; 'run-to-run spread' from one H–H pair (optional) | `20261215_A3.md`, `20261216_A3_re1.md` |
| A4 | E1 scoring cells | WARN | PASS | P11 − P01 holds the exposure×registration interaction; ordered split not stated | `20261216_A4.md`, `20261216_A4_re1.md` |
| A5 | E2 LR groups / DOF | WARN | PASS | 'not map learning; it is the camera movement' excludes map co-adaptation | `20261216_A5.md`, `20261216_A5_re1.md` |
| A6 | E3 epipolar term | WARN | PASS | scale invariance stated without the 1 mm pair-skip condition | `20261216_A6.md`, `20261216_A6_re1.md` |
| A7 | selection / confirmation | WARN | PASS | cost inputs read from run_meta.json, not cost.json; §5 diagnostics without sources | `20261216_A7.md`, `20261216_A7_re1.md`, `20261216_A7_re2.md` |
| A8 | test seal | PASS | PASS | test opened once after locked decisions; seal hashes complete | `20261216_A8.md`, `20261216_A8_re1.md` |
| A9-1 | numbers §2 | WARN | PASS | P11 recompute label ignores the aligned fallback; train-camera maxima only in per-model records | `20261216_A9-1.md`, `20261216_A9-1_re1.md`, `20261216_A9-1_re2.md` |
| A9-2 | numbers §3 | WARN | PASS | train (s) column without a raw source in the trace | `20261216_A9-2.md`, `20261216_A9-2_re1.md`, `20261216_A9-2_re2.md` |
| A9-3 | numbers §4 | WARN | PASS | plan.tsv …_CAND rows do not name the …_HE run folders | `20261216_A9-3.md`, `20261216_A9-3_re1.md` |
| A9-4 | numbers §5 | PASS | PASS | §5 numbers trace to the raw files | `20261216_A9-4.md`, `20261216_A9-4_re1.md` |
| A9-5 | numbers §6 | PASS | PASS | §6 test numbers trace to the raw files | `20261216_A9-5.md`, `20261216_A9-5_re1.md` |
| A9-6 | numbers §7 | PASS | PASS | §7 numbers trace to the raw files | `20261216_A9-6.md`, `20261216_A9-6_re1.md` |
| A9-7 | numbers §1/§8 | WARN | PASS | scoring column is a mean but not labelled; T211 interruption endpoint not evidenced | `20261216_A9-7.md`, `20261216_A9-7_re1.md` |
| A10 | deviations §9/§10 | WARN | PASS | BUNDLE-E / LAMBDA-HASH inaccurate, ORDER too strong, s03 attempts and s06t post-check failure missing | `20261216_A10.md`, `20261216_A10_re1.md`, `20261216_A10_re2.md` |
| A11-1 | EN wording | FAIL | PASS | single-seed E2/E3 observations worded as mechanisms ('as good as', 'harmful', 'improves') | `20261216_A11-1.md`, `20261216_A11-1_re1.md`, `20261216_A11-1_re2.md` |
| A11-2 | ZH wording | WARN | PASS | ZH: same scope issues; confirmation verdict worded as 'did not carry over' | `20261216_A11-2.md`, `20261216_A11-2_re1.md` |
| A12-1 | fig_e1_cells | WARN | PASS | tolerance / model count hand-typed; fixed dashes and clean-only controls not stated | `20261216_A12-1.md`, `20261216_A12-1_re1.md` |
| A12-2 | fig_e2_lr, fig_e2_curves | WARN | PASS | 13 dB and 9 dB PSNR axis floors not disclosed | `20261216_A12-2.md`, `20261216_A12-2_re1.md` |
| A12-3 | fig_e3_pairs, fig_e3_epipolar | WARN | PASS | '≤ 0.055 cm' false after rounding (max 0.055243); 0.5 m colour cap not in the caption | `20261216_A12-3.md`, `20261216_A12-3_re1.md` |
| A12-4 | fig_selection, fig_confirm | PASS | PASS | figures and captions correct | `20261216_A12-4.md`, `20261216_A12-4_re1.md` |
| A12-5 | fig_cost | PASS | PASS | figure and caption correct | `20261216_A12-5.md`, `20261216_A12-5_re1.md` |
| A13 | check scripts | FAIL | PASS | asserts skipped under python -O; results negatives accept any failure class; no timestamp / checker hash | `20261216_A13.md`, `20261216_A13_re1.md` |
| A14 | environment / host / writes | WARN | PASS | bundle provenance and read-only claims too absolute; per-step write-check gaps | `20261216_A14.md`, `20261216_A14_re1.md` |

## Required fixes (all made in s09)

| item | fix |
|---|---|
| A1 | §1 sources sentence for the GPU hours (step reports, formal_log.tsv, test wall_s sum); 23.7 h named as the s03 estimate |
| A2 | §1 and [BUNDLE-E]: bundle c for the s03 v2 pre-runs (T016, T017, R0 T018), T002 on the round-1 bundle, c→d file classes, d/e manifest checks, scorer-module provenance; new [S03-ATTEMPTS] |
| A3 | [HE-NOISE]: 'the one observed same-cell H–H difference' |
| A4 | summary, §2 and fig_e1_cells caption: ordered split, P11 − P01 measured with interpolated exposure |
| A5 | §3: 'supports a role for letting the cameras move', joint map training and exposure stated, one seed; 'much closer', 'in this run'; e2_traj train (s) source |
| A6 | summary and §4: scale invariance for pairs above the 1 mm skip; Q3 answer scoped |
| A7 | §5 sources of the rule-4 tables, conf_pairs ΔMAE (HE_vs_H) and cost-rule times (top-level train_wall_s = cost.json); results_check now checks that equality for all 116 trainings |
| A9-1 | e1_checks row label 'aligned where localw is not stored'; E1-4/E1-5/E1-7 sources; fig_e1_cells panel-e label 'round-1 localw (aligned if none)' (PNG re-made); the eight fixed Clean/Exposure models named, count checked |
| A9-2 | e2_traj note: train (s) = cost.json train_wall_s; emitter reads cost.json |
| A9-3 | §11: …_CAND rows resolve to …_HE (candidate.json) |
| A9-7 | cost_scr header 'Val scoring s, mean'; [POWER] evidence: set-aside train.log (mtime 19:57:32) and s06_reboot_check.txt |
| A10 | [BUNDLE-E], [ORDER], [HASH-NULL], [CACHE-TIME], [LAMBDA-HASH] corrected; new [S03-ATTEMPTS], [S06T-POST], [WRITECHECK]; [LIM-SCENE] names the failing and passing pairs; 55 s05 E1 re-scores (checked from formal_log.tsv) |
| A11-1 | summary, §3, §4, §5, §10 wording: one tested case / one seed / in this run; 'lowers P11'; 'not reproduced in all four (scene, seed) pairs: fails in fr1 k2 and fr3 k1'; '(one pair)' |
| A11-2 | ZH counterparts of all A11-1 changes |
| A12-1 | make_figures reads tolerance and model count from e1_checks.json; caption: seed-mean dashes, clean-only controls |
| A12-2 | captions: (a) P11 axis from 13 dB, curves' PSNR axes from 9 dB; figure_asserts checks the 9 dB floor (+ negative) |
| A12-3 | captions and §0/§4: '|ΔATE| < 0.06 cm' (strict bound computed and asserted); 'colour scale clipped at 0.5 m' |
| A13 | make_figures / figure_asserts refuse python -O; results negatives need their expected failure class; ZH caption mutation fixed + relabelled; table sign-flip and row-swap mutations; UTC stamp + checker sha256 in all four receipts |
| A14 | §1 'used read-only (write checks, §9)'; [WRITECHECK] with the s01/s02/s04 gaps and the s09 whole-period check |

## Optional fixes not made

| item | suggestion | why not |
|---|---|---|
| A1 | snapshot/hash of DECISIONS.md before the runs | DECISIONS.md may not be changed in s09; queue order is in [ORDER] |
| A2 | mirror the manifest-listed pyproject.toml files; s06_manifest.txt:1 says 's05' | earlier-step log/mirror scope; no result affected |
| A4 | add P11 − P10 as the complementary split | would add new numbers to the doc; the ordered split is now stated instead |
| A6 | a scale-control test through pair_loss near the 1 mm skip | needs a bundle change (frozen) |
| A7 | make selection/confirm read and hash cost.json; rerun and diagnostic-input hashes | bundle/outputs change (frozen); equality of the two sources is now checked |
| A8 | hash gate_s03_k23_accepted.json directly in the extra seal | would change a sealed outputs file |
| A9-3 | say common-depth MAE is pixel-pooled; residual means per 100-step window | precision note only |
| A9-6 | label coverage as 'P00 coverage' | precision note only |
| A9-7 | equal-run means and unamortized cache cost; 'queue row timestamps' instead of 'queue spans' | precision note only |
| A12-1 | offset seed markers to reduce overplotting | would change the PNG layout; not needed for correctness |
| A12-2 | quantify 'almost fully' as 92.9–106.3 % | would add a new number to a frozen caption template; left as is |
| A12-3 | Truth accessors for Figure 5's raw NPZ inputs | provenance refactor; figure values already checked |
| A12-5 | exact cache times 9.35 s / 9.78 s instead of 'a few seconds' | both values are in §5/§9 tables; caption left as is |
| A13 | bind prose numbers to specific rows/fields; recompute report-only facts from primary files | larger checker redesign; follow-up |
| A14 | continuous GPU logging and cryptographic snapshots at each step boundary | process change for future runs |

Optional suggestions that were taken: A3, A5, A9-1 (E1-7 labelled as a training-camera check), A9-2, A10, A11-1, A11-2, A13 (sign-flip and row-swap mutations).

## Re-review

Re-reviewed: every item, because every item's scope contains `remote-mirror/docs/results.md` (and the A12/A13 items the scripts / captions), which changed. Each re-review prompt gave only the prior Required fixes, the changed files and lines, and two questions (fixed? new error?). At most 2 re-review rounds were needed (limit 3).

| item | round 1 | re1 | re2 |
|---|---|---|---|
| A1 | WARN | PASS | — |
| A2 | WARN | WARN | PASS |
| A3 | WARN | PASS | — |
| A4 | WARN | PASS | — |
| A5 | WARN | PASS | — |
| A6 | WARN | PASS | — |
| A7 | WARN | WARN | PASS |
| A8 | PASS | PASS | — |
| A9-1 | WARN | WARN | PASS |
| A9-2 | WARN | WARN | PASS |
| A9-3 | WARN | PASS | — |
| A9-4 | PASS | PASS | — |
| A9-5 | PASS | PASS | — |
| A9-6 | PASS | PASS | — |
| A9-7 | WARN | PASS | — |
| A10 | WARN | WARN | PASS |
| A11-1 | FAIL | WARN | PASS |
| A11-2 | WARN | PASS | — |
| A12-1 | WARN | PASS | — |
| A12-2 | WARN | PASS | — |
| A12-3 | WARN | PASS | — |
| A12-4 | PASS | PASS | — |
| A12-5 | PASS | PASS | — |
| A13 | FAIL | PASS | — |
| A14 | WARN | PASS | — |

Edits made after an item's last re-review are confined to lines re-reviewed by the item that asked for them: [BUNDLE-E] (T017, 55 re-scores: A10 re2, A2 re2), [WRITECHECK] (A14 re1, A10 re2), §5 cost/ΔMAE sources (A7 re2), §2 note on the eight fixed models and the fig_e1_cells label (A9-1 re2), the e2_traj emitter (A9-2 re2).

## Checks after the fixes

- `scripts/results_check.py`: PASS (EN = tool `docs/results.md` = mirror; ZH); negatives 79/79, each detected by its expected failure class (`RESULTS_CHECK.json`, `RESULTS_CHECK_negative.json`).
- `scripts/figure_asserts.py`: PASS, 0 errors; negatives 84/84 (`FIGURE_ASSERTS.json`, `FIGURE_ASSERTS_negative.json`).
- The eight PNGs in `figures/` = tool `wp4v2/docs/figures/` = `remote-mirror/docs/figures/` (sha256); only `fig_e1_cells.png` changed in s09 (panel-e label).
