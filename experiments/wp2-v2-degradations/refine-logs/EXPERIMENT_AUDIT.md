# EXPERIMENT_AUDIT — wp2-v2-degradations (s13, 2026-12-05 – 2026-12-06 CET)

Chunked Codex audit (`.claude/skills/aris-orchestrator/references/chunked-audit.md`): one call per item, gpt-5.6-sol, read-only, approval never; every result file in `refine-logs/audit/` holds threadId, prompt, raw answer and scope sha256. Analysis study on a fixed 3DGS baseline, not a new method.

**Overall verdict: WARN** (worst final item; ERROR items: none). First round: PASS 3, WARN 17, FAIL 2. Final: PASS 21, WARN 1.

## Items

| item | scope | first round | final | one-line basis | result file(s) |
|---|---|---|---|---|---|
| A1 | split and leakage | WARN | **PASS** | split frozen before conditions, no train/val/test overlap; provenance_check P1/P4 ties every run to the split lock and the archived condition report | `20261205_A1.md`, `20261205_A1_re1.md`, `20261205_A1_re2.md`, `20261205_A1_re3.md` |
| A2 | GT and metrics | WARN | **PASS** | GT and metric code as frozen; evaluator fails loud on GT sha256 mismatch; provenance check verifies locked split/view file digests and required eval checks | `20261205_A2.md`, `20261205_A2_re1.md`, `20261205_A2_re2.md` |
| A3 | perturbation definitions, units, level lock | WARN | **PASS** | perturbation definitions, units and level locks match the frozen plan; the S03-6/O4 probe rule is now disclosed in the results | `20261205_A3.md`, `20261206_A3_re1.md`, `20261206_A3_re2.md` |
| A4 | test sealing and lock chain | WARN | **PASS** | test sealed until the manifest lock; lock chain consistent | `20261205_A4.md`, `20261205_A4_re1.md`, `20261205_A4_re2.md` |
| A5-1 | numbers §3/§4.1/§4.2 (fr1) | WARN | **PASS** | §3/§4.1/§4.2 fr1 numbers match report tables (re-checked after redeploys) | `20261205_A5-1.md`, `20261205_A5-1_re1.md`, `20261206_A5-1_re2.md` |
| A5-2 | numbers §4.3–§4.5 (fr3) | WARN | **PASS** | §4.3–§4.5 fr3 numbers match | `20261205_A5-2.md`, `20261205_A5-2_re1.md` |
| A5-3 | numbers §5 (O15 table) | WARN | **PASS** | §5 O15 table numbers match | `20261205_A5-3.md`, `20261205_A5-3_re1.md`, `20261206_A5-3_re2.md` |
| A5-4 | numbers §6 (so3 vs fixed, ATE) | FAIL | **PASS** | §6 so3 vs fixed and ATE numbers match; columns described (fixed includes densify k = 2, 3) | `20261205_A5-4.md`, `20261205_A5-4_re1.md`, `20261205_A5-4_re2.md` |
| A5-5 | numbers §7 (interaction) | WARN | **PASS** | §7 interaction numbers match | `20261205_A5-5.md`, `20261205_A5-5_re1.md` |
| A5-6 | numbers §1/§8/§9 (run set, cost, infrastructure) | WARN | **PASS** | §1/§8/§9 run set, cost and infrastructure numbers match | `20261205_A5-6.md`, `20261205_A5-6_re1.md` |
| A6 | single variable and pairing | WARN | **PASS** | single variable per run and pairing hold | `20261205_A6.md`, `20261205_A6_re1.md` |
| A7 | scheduling rules, exclusions, count 406 | WARN | **WARN** | scheduling and exclusion rules followed; 406 counted runs; 4 excluded attempts disclosed | `20261205_A7.md` |
| A8 | honesty of revisions and decisions | WARN | **PASS** | revisions and decisions honestly recorded; O6 and O14 disclosed in results §9 | `20261205_A8.md`, `20261206_A8_re1.md`, `20261206_A8_re2.md` |
| A9-1 | wording EN | WARN | **PASS** | EN wording without overstatement or causal claims | `20261205_A9-1.md`, `20261206_A9-1_re1.md` |
| A9-2 | wording ZH | WARN | **PASS** | ZH wording matches EN | `20261205_A9-2.md`, `20261206_A9-2_re1.md`, `20261206_A9-2_re2.md` |
| A10-1 | figures: criterion curves | PASS | **PASS** | criterion curves match data; unchanged by s13 | `20261205_A10-1.md`, `20261206_A10-1_re1.md` |
| A10-2 | figures: verdict maps | WARN | **PASS** | verdict maps match data; coincident ℓ_D/ℓ_P both visible | `20261205_A10-2.md`, `20261206_A10-2_re1.md` |
| A10-3 | figures: trajectories | WARN | **PASS** | trajectory figures match data | `20261205_A10-3.md`, `20261206_A10-3_re1.md` |
| A10-4 | figures: interaction | PASS | **PASS** | interaction figures match data; unchanged by s13 | `20261205_A10-4.md`, `20261206_A10-4_re1.md` |
| A10-5 | figures: render grids | WARN | **PASS** | render grids: correct columns, views, provenance | `20261205_A10-5.md`, `20261206_A10-5_re1.md` |
| A11 | check scripts and negative controls | FAIL | **PASS** | checks cover numbers, claims, figures; negatives mutate real inputs | `20261205_A11.md`, `20261205_A11_re1.md` |
| A12 | environment and hosts | PASS | **PASS** | env locks identical (package state), va GPU 6/7 only, no tool run after the 06:49:39 upgrade | `20261205_A12.md`, `20261206_A12_re1.md` |

## Fixes applied (Required fixes → what was done)

- **A1**: scripts/s13_tools/provenance_check.py (406 runs, host-exact, P0–P4 + locked-file digests) with real-mutation negatives N0–N7 (DECISIONS S13-3)
- **A2**: provenance_check: locked-file digests on both hosts, required test_split check (N6/N7); no re-evaluation (S13-3)
- **A3**: results §9 (EN+ZH): S03-6/O4 probe bullet added (DECISIONS S13-5); locks unchanged
- **A4**: §2 wording: "no scripted pre-lock read of sealed/ was detected; it cannot exclude a manual read" (EN+ZH)
- **A5-1**: (first-round WARN wording fixed in s13 fix batch F1–F8, S13-1)
- **A5-2**: "well below" → "below" (EN), 远低于 → 均低于 (ZH)
- **A5-3**: §5: seed settings, q = mean over 5 four-reference sets, fr1 test pose rows, "perturbed run"
- **A5-4**: §6 intro/preamble/obs. 3 and §10 so3 line reworded; computed ATE claims in results_check (S13-2; recompute option rejected as gate 4)
- **A5-5**: §7: pose axes use the frozen fallback (plan §7.4)
- **A5-6**: §8 non-causal timing wording, "Known contributors (not a quantified decomposition)"
- **A6**: §9: O14 environment-only bullet, --vis tensorboard bookkeeping bullet
- **A8**: §9 O6 bullet; O14 bullet with A/B and 13:50 CET switch (S13-4)
- **A9-1**: "below"; §8 non-causal timing
- **A9-2**: 均低于; ZH header sentence on R7 deleted (S13-4)
- **A10-2**: ℓ_P outline outside ℓ_D (s12_figures.py), 4 fig_scores PNG regenerated; caption: P counts vs hatched levels, ordinal columns
- **A10-3**: caption: floor also covers small drift_yaw input RPE translation
- **A10-5**: caption: host/path/sha256 for render files, path/sha256 for GT frames
- **A11**: results_check R9 re-hashes all FIGURE_ASSERTS inputs (+N28, N27); provenance_check host-exact with required checks and input digest; real-overlay negatives N0–N7

## Remaining WARN and handling

- **A7 (WARN)**: Required fix asks for a prospectively frozen infrastructure-failure requeue rule; cannot be made retroactively. O16 manual requeue stays a disclosed deviation (DECISIONS O16, results §1 and §9); no number or verdict depends on it.

## Optional fixes not applied

Not applied (no effect on numbers or verdicts): S11-4 exact-fraction alternative (A8); "grey = not evaluated" label (A10-5); shared y-range note (A10-3); normalising conda lock header comments (A12); renaming enqueue field `inputs` (A7); per-view GT hashes inside metric files (A2, needs re-evaluation = gate 4; replaced by the provenance cross-check, S13-3).

## Re-audit table

| item | round | previous → this | file |
|---|---|---|---|
| A1 | re1 | WARN → WARN | `20261205_A1_re1.md` |
| A1 | re2 | WARN → PASS | `20261205_A1_re2.md` |
| A1 | re3 | PASS → PASS | `20261205_A1_re3.md` |
| A2 | re1 | WARN → WARN | `20261205_A2_re1.md` |
| A2 | re2 | WARN → PASS | `20261205_A2_re2.md` |
| A3 | re1 | WARN → PASS | `20261206_A3_re1.md` |
| A3 | re2 | PASS → PASS | `20261206_A3_re2.md` |
| A4 | re1 | WARN → WARN | `20261205_A4_re1.md` |
| A4 | re2 | WARN → PASS | `20261205_A4_re2.md` |
| A5-1 | re1 | WARN → PASS | `20261205_A5-1_re1.md` |
| A5-1 | re2 | PASS → PASS | `20261206_A5-1_re2.md` |
| A5-2 | re1 | WARN → PASS | `20261205_A5-2_re1.md` |
| A5-3 | re1 | WARN → WARN | `20261205_A5-3_re1.md` |
| A5-3 | re2 | WARN → PASS | `20261206_A5-3_re2.md` |
| A5-4 | re1 | FAIL → WARN | `20261205_A5-4_re1.md` |
| A5-4 | re2 | WARN → PASS | `20261205_A5-4_re2.md` |
| A5-5 | re1 | WARN → PASS | `20261205_A5-5_re1.md` |
| A5-6 | re1 | WARN → PASS | `20261205_A5-6_re1.md` |
| A6 | re1 | WARN → PASS | `20261205_A6_re1.md` |
| A8 | re1 | WARN → FAIL | `20261206_A8_re1.md` |
| A8 | re2 | FAIL → PASS | `20261206_A8_re2.md` |
| A9-1 | re1 | WARN → PASS | `20261206_A9-1_re1.md` |
| A9-2 | re1 | WARN → WARN | `20261206_A9-2_re1.md` |
| A9-2 | re2 | WARN → PASS | `20261206_A9-2_re2.md` |
| A10-1 | re1 | PASS → PASS | `20261206_A10-1_re1.md` |
| A10-2 | re1 | WARN → PASS | `20261206_A10-2_re1.md` |
| A10-3 | re1 | WARN → PASS | `20261206_A10-3_re1.md` |
| A10-4 | re1 | PASS → PASS | `20261206_A10-4_re1.md` |
| A10-5 | re1 | WARN → PASS | `20261206_A10-5_re1.md` |
| A11 | re1 | FAIL → PASS | `20261205_A11_re1.md` |
| A12 | re1 | PASS → PASS | `20261206_A12_re1.md` |

## Checks after the last fix

Last check run `refine-logs/orchestration/s13_checks_20261206_004845.log` (after deploy s13_8, va `docs/results.md` = local build, sha256 prefix b6df8aae99b2): figure_asserts 1354/1354 (`refine-logs/FIGURE_ASSERTS.json`), results_check 120/120 (`refine-logs/RESULTS_CHECK.json`, incl. R9 re-hash of all FIGURE_ASSERTS inputs), negative controls 29/29 (`RESULTS_CHECK_negative.json`) and 26/26 (`FIGURE_ASSERTS_negative.json`); provenance_check 406 runs (va 288, tool 118) all_ok (`refine-logs/audit/s13_provenance_check.json`), provenance negatives N0–N7 as expected (`refine-logs/audit/s13_provenance_negatives.log`).

## Effect on claims

No result number, run, verdict, threshold, frozen definition or protocol changed in s13; no retraining or re-evaluation; no gate 4. All changes are wording, captions, one figure outline, and stronger checks.
