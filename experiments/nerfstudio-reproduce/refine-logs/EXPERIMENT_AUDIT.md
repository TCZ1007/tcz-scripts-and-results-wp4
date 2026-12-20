# Experiment Audit Report

**Date**: 2026-11-19
**Auditor**: Codex MCP `gpt-5.6-sol`, reasoning `ultra`, read-only sandbox (cross-model; the executor passed only file paths and the checklist)
**Project**: nerfstudio-reproduce (splatfacto N0/N0b/N2 vs official 3DGS E0, T&T truck)
**Trace**: `.aris/traces/experiment-audit/2026-11-19_run01/` (full prompt, response, threadId `01a1f2a8-7a5b-7992-b1b0-0c124c71c687`)
**New evidence collected for this audit**: remote `scripts/60_code_state.sh` → `remote-mirror/logs/audit/60_code_state_20261119.txt` (raw git and package-hash output; it was not interpreted before being sent)

## Overall Verdict: FAIL

## Integrity Status: fail

The reviewer found **no** model-derived GT, **no** prediction-dependent normalization, and **no** missing headline result files; every main-table number matches its `results.json`. The FAIL has two concrete reasons:
1. A derived number in `RESULTS_ANALYSIS.md:15` is wrong: the SSIM gap is "about 49×" the rerun difference, but from raw values it is **47.4×** (it was computed from rounded display values). The LPIPS 59× is correct (58.9×).
2. GT byte identity with E0 cannot be re-checked independently. The pipeline checked it at run time (sha256 per view, all 32 required), but only booleans were kept: no PNGs and no per-view hash manifest are in the mirror. Only 3/32 pairs (the fig1 views) can be re-verified locally, and all 3 are equal.

The reviewer states explicitly that this is a reproducibility and evidence-retention failure, not evidence that the GT differed or that scores were fabricated.

## Checks

### A. Ground Truth Provenance: PASS
Model output is never used as GT. The main GT is copied from E0's official GT (`remote-mirror/scripts/30_render_test_png.py:141-144`); turbo GT is decoded from the dataset JPEG (`:145-159`); E0's GT comes from official `render.py` as `view.original_image`; `07_decode_diff_all.jsonl:2` shows that all 32 E0 GTs equal a direct dataset decode. Metrics come from the official `metrics.py` (`20_run_ns.sh:88-90,103-106`).

### B. Score Normalization: PASS
Official SSIM / PSNR (peak 1.0) / LPIPS-VGG, arithmetic means; no denominator depends on the predictions. `clamp(0,1)` is fixed-domain clipping. The fig1 percentile cap only affects error-map colours, and the caption says so.

### C. Result File Existence: FAIL
Passes: all files exist; all 8 `per_view.json` means equal `results.json` (≤2.45e-6); main-table values and differences are exact; the tracker shows DONE for the reported runs. Fails:
1. `RESULTS_ANALYSIS.md:15`: 49× should be 47.4×.
2. E0b − E0 (−0.053 dB) is sourced to `PROGRESS_LOG.md` in `EXPERIMENT_RESULTS.md:5,30`. The value is correct (−0.0528 dB from `../3dgs-reproduce/remote-mirror/outputs/E0b_truck_curves/results.json`), but the cited source is not that file.
3. `EXPERIMENT_TRACKER.md:15` still has the superseded N2 rotation values (float32 acos).
4. The all-32 GT byte identity cannot be reconstructed from retained files (see F3).

### D. Dead Code Detection: PASS
All metric and statistics functions are called. Cleanup only: unused `show` parameter and a stale comment in `scripts/analyze_results.py:39,72`; very small sign-test p-values print as `0.0000`.

### E. Scope Assessment: PASS (narrowly)
One scene, 219/32 views, one run per configuration plus one same-seed rerun per implementation. The documents disclose this ("one rerun, not variance", "no variance or confidence interval") and never use "comprehensive", "extensive" or "robust".

### F. Evaluation Type: real_gt
E0, N0/N0b/N2 unified (E0 GT), turbo-GT sensitivity, E0 GT sensitivity, ns-eval (appendix) and M0 smoke are all `real_gt`. Split checks, decode probes, code-state checks, pose export and the VRAM/curve figures are diagnostics.

## User focus points

| # | Point | Status | Evidence |
|---|---|---|---|
| F1 | Main-table numbers can be found in results.json | **FAIL** (main table itself exact; the one wrong number is the derived 49× in the analysis) | `outputs/*/unified/results.json:3-5`, E0 `results.json:3-5`; error at `RESULTS_ANALYSIS.md:15` |
| F2 | Test list = E0 | **PASS** | SPLIT file, E0 `test_views.txt`, M0a `test_names.txt` and every N-run `names.txt` share one sha256 (`bede9218…`); ordered equality checked by `M0a_dataparser/check.log:3-20` and `30_render_test_png.py:96-105` |
| F3 | Main GT byte-identical to E0 GT | **FAIL** (not independently verifiable) | Run-time check: `30_render_test_png.py:130,153-159,174-190`; per-view booleans in `render_export.json`. Locally verifiable: 3/32 (`figures/data/SHA256SUMS.remote`) |
| F4 | No unverified attribution of N0 − E0 | **PASS** | `EXPERIMENT_RESULTS.md:32-34,207-216`; `RESULTS_ANALYSIS.md:17,27,39,41-48` (decoder idea labelled "not tested") |
| F5 | N2 interpretation states test poses unaligned | **PASS** | `EXPERIMENT_RESULTS.md:135-137`; `RESULTS_ANALYSIS.md:29-32`; `figures/FIGURES.md:61-62` |
| F6 | nerfstudio / gsplat code unmodified | **PASS** with caveats | `logs/audit/60_code_state_20261119.txt`: HEAD `6b60855` = `v1.1.5`, 0 tracked/untracked changes, nerfstudio RECORD 20/20, gsplat RECORD 1719/1719; per-run pre/post snapshots in `run_meta.json`; gsplat JIT `.so` unchanged across runs. Caveats: the full RECORD check was run on 11-19 (after the runs); the `.so` is only checked for stability, not against a reference; `60_code_state.sh` does not exit non-zero on a mismatch |

## Action Items
1. Fix `RESULTS_ANALYSIS.md:15`: SSIM ≈ 47.4× (from raw values), LPIPS ≈ 59×.
2. Make GT byte identity re-checkable: a read-only remote script that writes a 32-row manifest (render index, view name, sha256 of E0 GT, sha256 of the main GT in N0/N0b/N2 `unified/`) after the fact, pulled into the mirror; compare locally.
3. Cite `../3dgs-reproduce/remote-mirror/outputs/E0b_truck_curves/results.json` as the E0b source; update the N2 rotation values in `EXPERIMENT_TRACKER.md:15`.
4. `scripts/analyze_results.py`: check all three metric key sets (not only PSNR) and the E0 names; drop the unused parameter and stale comment; print small p-values in scientific notation (or remove them; they are not reported).
5. Optional hardening: `60_code_state.sh` exits non-zero on any mismatch; `50_export_pose_per_cam.py` header says it writes a JSON; `40_gt_sensitivity_e0.sh` requires the exact 3DGS HEAD and includes untracked files.

## Claim Impact
- C1 (PSNR N0 ≈ E0 within one rerun difference; sign depends on GT): **supported**
- C2 (SSIM/LPIPS slightly worse for N0, same sign under both GTs, 28/32 views): **needs qualifier** (fix the 49× ratio; GT byte identity not independently re-verifiable until item 2)
- C3 (large per-view PSNR differences that cancel on average, reproducible across the rerun): **supported**
- C4 (N0 cheaper in time / VRAM / Gaussians; direction only): **supported**
- C5 (N2 lower on all 32 views; not interpretable as worse reconstruction because test poses are unaligned): **supported**
- C6 (evaluation pipeline self-consistent; main GT = E0 GT): **needs qualifier** (run-time evidence only, until item 2)
- C7 (nerfstudio / gsplat unmodified): **supported** (caveats under F6)

## Fix status (2026-11-19, after the audit; verdict above unchanged until an independent re-audit)

| Action item | Status | Evidence |
|---|---|---|
| 1. SSIM ratio | Fixed: now 47× vs N0b−N0 and 52× vs E0b−E0 (LPIPS 59× / 47×), computed from unrounded values by `scripts/analyze_results.py` | `RESULTS_ANALYSIS.md` finding 2 |
| 2. GT byte identity re-checkable | Fixed: remote `scripts/70_gt_hash_manifest.py` wrote a 576-row sha256 manifest (9 dirs × gt/renders × 32 views; corrected from "12 dirs", which was the number of checks) after the runs; all 12 equality checks are 32/32 (main GT of N0/N0b/N2 and E0_gt_sensitivity == E0 official GT; renders identical in both eval dirs; turbo GT consistent). `analyze_results.py` re-derives these checks from the raw TSV rows and cross-checks the 3 locally pulled fig1 GTs | `remote-mirror/logs/audit/gt_hash_manifest.{tsv,json}`, `70_gt_hash_manifest.txt` |
| 3. E0b source; tracker | Fixed: E0b − E0 now computed from `../3dgs-reproduce/remote-mirror/outputs/{E0_truck_default,E0b_truck_curves}/results.json` (−0.0528 dB / −0.00011 / −0.00030, now also in the main table); tracker N2 rotation corrected | `EXPERIMENT_RESULTS.md:5,30`; `EXPERIMENT_TRACKER.md` R005 |
| 4. `analyze_results.py` | Fixed: all three metric key sets checked; SPLIT == E0 `test_views.txt` == every `names.txt` (ordered); recomputed E0 == published; GT manifest re-check; unused parameter and stale comment removed; p-values in scientific notation, labelled descriptive | `scripts/analyze_results.py` (exit 0) |
| 5. Hardening | Done: `60_code_state.sh` v2 exits 1 on any deviation (HEAD/tag, tracked+untracked changes, RECORD hashes, pinned versions, gsplat JIT `.so` sha256 == the value recorded by all runs) → RESULT OK; `40_gt_sensitivity_e0.sh` now requires 3dgs HEAD `54c035f` and checks untracked files (submodule build artifacts ignored), only for future re-runs; `50_export_pose_per_cam.py` header states what it writes. Remote offline tests: ALL PASS | `remote-mirror/logs/audit/60_code_state_20261119_v2.txt` |
| Figure-review notes | `gen_fig2` axis limit includes N0b; `gen_fig5` docstring states exactly what it asserts; all figures rebuilt | `figures/` |

Remaining limits (not fixable after the fact): the manifest and the RECORD check were made after the runs, so they show the current files, which match the run-time booleans and the `.so` hashes recorded during the runs; the gsplat JIT pin shows "same binary as in the runs", not "bit-identical to a fresh build".

## Round 2 (2026-11-19, reduced scope): **PASS**

**Mode** (chosen to save Codex tokens): the mechanical checks run in a deterministic local script; the reviewer (Codex `gpt-5.6-sol`, effort `high`, read-only) audits only that script, its output and the two scripts that produced its evidence. It does not re-read every result file. Trace: `.aris/traces/experiment-audit/2026-11-19_run02/` (condensed), thread `01a1f30e-4601-70e2-87fc-10fe3e23e341`.

**Checker**: `scripts/reaudit_check.py` (stdlib only; `python3 scripts/reaudit_check.py --json refine-logs/REAUDIT_CHECK.json`) → **216 checks, all pass**. It covers:

| Section | Checks | What it does |
|---|---|---|
| F1 | 55 | Every main / 2×2 / sign / per-view / cost / N2 / ns-eval number is regenerated from `results.json`, `per_view.json` and raw logs (stages.tsv, vram.csv, gaussians.csv, torch byte counts, ns_eval.json; E0 from its own raw logs), and must appear as an exact string in the right table section or row. No "49×" ratio remains. |
| F2 | 14 | SPLIT == E0 `test_views.txt` == M0a `test_names.txt` == every `names.txt` (byte-level sha256) |
| F3 | 33 | GT byte identity re-derived from the raw rows of the 576-row manifest (validated count, uniqueness, 64-hex); main GT == E0 GT 32/32 for N0/N0b/N2 and the E0 sensitivity run; turbo consistency; negative controls; 12 locally pulled PNGs (3 per category) match the manifest |
| F4 | 4 | Every line in the claims docs that contains a causal word or inferential connector is on a reviewed allowlist (exact line hash + justification, 17 lines). Any new or edited such line fails. |
| F5 | 6 | The N2 limitation phrase appears in Table 5, finding 5, the Fig. 5 caption and tracker R005 |
| F6 | 38 | `60_code_state.sh` v3 log parsed structurally (single final `RESULT: OK`; HEAD/tag; clean clone incl. untracked; RECORD 20/20 + 1719/1719; editable-install provenance; no gsplat files outside RECORD; JIT `.so` == the hash recorded by every run); its 3 negative tests; raw pre/post snapshots identical for M0/N0/N0b/N2 |
| R1 | 66 | Per-view means == `results.json`; key sets; superseded rotation values only on 5 reviewed lines; corrected values in Table 5 and tracker; E0b source in the data-sources line; `analyze_results.py` exits 0; hardened guards present in the `40_*` and `50_*` scripts |

**Checker self-test**: `refine-logs/REAUDIT_NEGATIVE_TESTS.txt` shows 9 injected errors on a scratch copy, each caught by the intended check (exit 1). The injected errors: a changed table number; added "caused by", "therefore" and "thus" claims; swapped table cells; a moved citation; a flipped GT hash; the N2 limitation moved out of its section; a contradictory RESULT line.

**Reviewer rounds**:
- 2a: **FAIL**. The F4 qualifier and heading exemption were too weak (CRITICAL). There were also MAJOR issues with unscoped matching, summary-only cost values, unvalidated manifest rows and the producer not failing fast.
- 2b: **FAIL**. The causal trigger missed "therefore/thus" (CRITICAL), and four partial items remained.
- 2c: **PASS**. All items closed and no new CRITICAL/MAJOR issues. One MINOR docstring item was fixed afterwards.

**Doc change made during round 2**: the correction note in `RESULTS_ANALYSIS.md` no longer quotes the old ratio; it points to this report.

**Accepted limits (unchanged)**:
- The manifest and code-state evidence were collected after the runs. They show today's files, which agree with the hashes and booleans recorded at run time.
- RECORD is the installer's own baseline.
- The JIT pin shows "same binary as in the runs", not "identical to a fresh build".
- The per-run 3DGS snapshots record tracked status only.
- TB `Train Total` and the per-step sums are read from `summary.json` (the TB event files are not mirrored).
- Round 2 did not repeat round 1's full-file reading. It relies on the checker plus round 1's PASS on checks A, B, D and E.
