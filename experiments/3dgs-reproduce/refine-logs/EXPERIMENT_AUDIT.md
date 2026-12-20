# Experiment Audit Report — run03 (trimmed re-audit)

**Date**: 2026-11-16 (18:04)
**Auditor**: External reviewer gpt-5.6-sol via Codex MCP, reasoning effort high, read-only sandbox, new thread `01a1e552-0554-7f10-b083-6ce302a76a2d`.
**Project**: 3dgs-reproduce: reproducing official 3DGS (commit `54c035f`) on Tanks&Temples truck with an RTX 4060 Ti 16GB
**Scope**: re-checked the run02 action items and the files changed since run02. The prompt is in `audit_evidence/reaudit_run03_prompt.md`.
**Trace**: `/Users/yiwei/codes/vamr/.aris/traces/experiment-audit/2026-11-16_run01/004-re-audit-run03`
**Previous reports**: [run01](EXPERIMENT_AUDIT_20261116_run01.md) · [run02](EXPERIMENT_AUDIT_20261116_run02.md)

## Overall Verdict: FAIL

## Integrity Status: warn

The reviewer wrote: "The experimental result itself remains supported". All result numbers and unit conversions in the changed files trace to raw files, and all four substantive run02 items (H1–H4) are **FIXED**. The FAIL comes from the strict "every factual claim must trace" rule (C/G2): **process records** in the progress log and the audit report contain a malformed timestamp, an inaccurate description of the checker, and self-test results with no saved output. The checker (H5) is only partially fixed.

## Checks

| Check | run01 | run02 | run03 |
|---|---|---|---|
| A. GT provenance | PASS | PASS | **PASS** |
| B. Score normalization | PASS | PASS | **PASS** |
| C. Numeric / factual traceability | FAIL | FAIL | **FAIL** (process records only; every result number traces) |
| D. Dead code | WARN | WARN | **WARN** (official unused functions; no effect) |
| E. Scope | PASS | PASS | **PASS** |
| F. Evaluation type | real_gt | real_gt | **real_gt** |
| G1/G3/G6 | PASS | PASS | **PASS** |
| G2 | FAIL | FAIL | **FAIL** (same as C) |
| G4 no 16GB attribution / no E0b causal claim | FAIL | PASS | **PASS** |
| G5 paper comparison | PASS | PASS | **PASS** (item 7 still deliberately not done, and disclosed) |

### run02 action items (H)
| # | Item | Verdict | Reviewer's independent check |
|---|---|---|---|
| H1 | fig7 caption after 15k | **FIXED** | E0b [15k,16.5k) 8399–11277 MiB, ≥16.5k 7683–8109 MiB, E0 ≥15k 7541 MiB; GiB conversions correct |
| H2 | 8.0 GB → 8005 MiB (7.82 GiB) | **FIXED** (substantively) | However, the run02 fix-status claim that there is "no other VRAM amount in decimal GB" is too absolute: PROGRESS_LOG:202 deliberately contains the correct conversion 0.36–4.48 GB |
| H3 | environment.md | **FIXED** | The diff against `.bak_..._pre_run02_fix` has only the two intended hunks; the install order matches the logs |
| H4 | Window boundaries / approximation | **FIXED** | Independently recomputed: strict window 2146/3662, inclusive window 1464/3052; the overall range is 342–4276 MiB under both; 0.33–4.18 GiB / 0.36–4.48 GB |
| H5 | check_audit_fixes.py | **PARTIALLY FIXED** | Read-only behaviour, 4d, 4f, new checks and input hashing are fixed, and the sha256 values in the .out.txt match the current files. But some checks can still pass vacuously or don't fully test what their names say (below) |

### New problems (all in process records)
1. `PROGRESS_LOG.md:202`: the timestamp `2026-11-16 18:0x` is malformed.
2. `PROGRESS_LOG.md:246`: says the checker only searches "conclusion lines". The implementation actually searches every claim line outside the audit/fix sections, so the description is wrong.
3. `EXPERIMENT_AUDIT.md` (run02 fix-status table, row 2) says "no other VRAM amount in decimal GB" too absolutely; the correct conversion 0.36–4.48 GB does appear.
4. `PROGRESS_LOG.md:246` and run02 fix-status table row 5: the claims "5 planted errors → 8 FAILs" and "mtimes unchanged" have no saved output, so they cannot be verified.

### Assessment of check_audit_fixes.py
- **Sound now**: read-only (temp dir + `--out`), 4d (correct conversion), 4f (checks the document text), 7a/7d, and the sha256 values match the current files. The reviewer's sandbox has no writable temp dir, so it could only run up to check 3e.
- **Still weak**: 3b (the values may appear on any line, not necessarily in the table); 4a′ (lexical; would pass on comments too); 5a (a short list of causal phrases); 6d (one historical note makes every `ee8fb151` in §8 pass); 6f (only checks that substrings are present, not their order or the pre_tb timestamp); 7a (doesn't tie each value to its interval); 7c (a wrong value on a line containing "正确换算" or "除以 1000" would be let through).
- **Missing**: the comparison against the `pre_run02_fix` .bak; the process records (they are skipped by design, which is why it couldn't catch new problems 1–4); a saved output for the planted-error/mtime self-tests; checks only cover consistency between the current files and record nothing about the trusted baseline.

## Action Items
1. PROGRESS_LOG:202: replace `18:0x` with the real time, or drop the time.
2. PROGRESS_LOG:246: change "only searches conclusion lines" to "only searches claim lines outside the audit/fix-record sections".
3. Change the run02 fix-status table, row 2, to "no other VRAM amount in decimal GB that lacks a conversion note".
4. Save the planted-error and mtime self-tests as a script with saved output (for example `analysis/selftest_check_audit_fixes.sh` + `.out.txt`), or remove those claims.
5. check_audit_fixes.py: tie 3b to the table rows; check 4a′ on code lines only; make 6d accept only lines that carry their own context; have 6f check the order (timestamps or line numbers); have 7a check each value next to its interval; narrow the 7c exception to an exact match on the correct conversion values; add a diff against `pre_run02_fix`.
6. (Optional, carried over) Paper excerpt / sha256.

These are all process-record or tooling issues; none of them changes a result. **The reviewer's run03 assessment of the experimental results**: they are supported, and every number traces.

## Claim Impact
- C1 E0 PSNR 25.439 / SSIM 0.8808 / LPIPS 0.1433 (single run): **supported**
- C2 No OOM on 16GB; training peak 8005 MiB (7.82 GiB): **supported**
- C3 M2 not triggered: **supported**
- C4 Same-seed rerun gap −0.053 dB (2 samples; ddof=1 SD 0.23 dB): **supported**
- C5 Comparison with the paper's truck numbers: **needs qualifier** (the original is not in the repo; disclosed)
- C6 E0b VRAM higher than E0, cause undetermined: **supported as an observation** (non-causal wording; the window is labelled approximate; numbers reproduce)
- C7 atomic-add: **supported as an unverified hypothesis**

## Fix status (2026-11-16, after run03) — closed without another re-audit
At the user's decision, the process-record items were fixed and the audit loop **ends here**. These fixes have not been re-audited.
| # | Action item | Status |
|---|---|---|
| 1 | PROGRESS_LOG:202 `18:0x` | Fixed: changed to "exact time not recorded" |
| 2 | PROGRESS_LOG:246 "conclusion lines" | Fixed: now "lines outside the audit/fix-record sections" |
| 3 | run02 fix-status table row 2, "no other decimal GB" | Fixed in the archived run02 report: changed to "no other VRAM amount in decimal GB without a conversion note", with a note on the correction |
| 4 | Self-test had no saved output | Fixed: `analysis/selftest_check_audit_fixes.py` → `analysis/selftest_check_audit_fixes.out.txt`. Test 1: running the checker on the real repo left all 236 files' size, mtime_ns and sha256 unchanged. Test 2: the unmodified copy passes 35/35; each of the 5 planted errors, planted one at a time, is caught (2b+2c / 5a / 7a / 7c+7d / 4a+4b). The earlier "5 errors → 8 FAILs" had all 5 planted at once and was never saved; it is replaced by this output. The PROGRESS_LOG entry and the archived run02 report both have notes added. While writing the self-test, I found that the checker also scanned the self-test script itself (its planted strings are test fixtures), so I excluded it from the scan |
| 5 | Weak checks in check_audit_fixes.py (3b, 4a′, 5a, 6d, 6f, 7a, 7c; the pre_run02_fix diff) | **Not done** (the user chose to stop here). The checker is a helper tool; it is not evidence for the results. Its known weaknesses are listed in the "Assessment of check_audit_fixes.py" section above |
| 6 | Paper excerpt / sha256 | Not done (optional) |
