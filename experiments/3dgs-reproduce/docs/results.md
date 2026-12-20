# Results

All numbers below come from real runs on this host. Each table names its raw file. Paths
are relative to `/home/ryan/ws/vamr/3dgs/`; the same files are mirrored in the project repository
under `3dgs-reproduce/remote-mirror/`. Metric definitions and how memory and time are measured:
[evaluation.md](evaluation.md). Commands and parameters: [training.md](training.md).

**Common conditions for every run.** Official code `54c035f` (unmodified) · env
`gaussian_splatting@e175637c` · official `tandt_db` *truck*, 251 images at 979×546 · `--eval`,
llffhold 8 → 219 train / 32 test, the same split in every run · seed 0 (official `safe_state`) ·
RTX 4060 Ti 16GB (16380 MiB). **Every run was done once.**

| Run | Role here |
|---|---|
| `E0_truck_default` | **The only main result** (§2, §3, §4) |
| `E0b_truck_curves` | Identical to E0 plus `--test_iterations` every 500. Used only for the evaluation curves (§5) and the same-seed rerun difference (§6) |
| `M0_smoke_r2` | Pipeline check (1000 iterations); not reported as a result |

## 1. Summary

- The unmodified official 3DGS, with all default parameters, trains *truck* to 30k iterations on
  a 16 GB RTX 4060 Ti **without OOM**. Peak training memory was 8005 MiB (7.82 GiB, nvidia-smi
  whole-device), 49% of the card. The memory-adaptation runs E1–E3 were therefore not needed
  ([training.md §3](training.md#3-memory-plan-for-16-gb)).
- Test metrics (E0): PSNR **25.439 dB**, SSIM **0.8808**, LPIPS **0.1433**, with 2,050,685
  Gaussians, after 43.1 min of training.
- The paper's *truck* numbers are 25.187 / 0.879 / 0.148. Our single run is in the same range
  and slightly better on all three metrics. We do not attribute the difference to any cause.
- A same-seed rerun (E0b) differed by −0.053 dB PSNR and +0.54% Gaussians. That is two samples,
  not a variance estimate.

## 2. Main result (E0)

**Table 1. Official 3DGS defaults on Tanks&Temples *truck*, 32 test views.**
Sources: `outputs/E0_truck_default/results.json` (metrics), `logs/train/E0_truck_default/summary.json`
(times, nvidia-smi peaks, Gaussians), `outputs/E0_truck_default/_wrap/{train,render,metrics}_torch_mem.json` (torch peaks).

| Item | Value |
|---|---|
| PSNR ↑ | **25.439** dB |
| SSIM ↑ | **0.8808** |
| LPIPS (VGG) ↓ | **0.1433** |
| Final number of Gaussians | 2,050,685 (1,680,282 at 7k) |
| Training time (`train.py` wall, 30k iterations, incl. the 7k/30k evaluations and saves) | 2583 s (43.1 min) |
| Rendering time (`render.py` wall: load + 219 train + 32 test views) | 94 s |
| Evaluation time (`metrics.py` wall, 32 test views) | 39 s |
| Peak VRAM, nvidia-smi (train / render / metrics) | 8005 / 4917 / 2943 MiB |
| Peak VRAM, torch max allocated (train / render / metrics) | 5377 / 3457 / 1208 MiB |
| Peak VRAM, torch max reserved (train / render / metrics) | 7188 / 3852 / 1416 MiB |
| OOM | none (`num_ooms=0`, `num_alloc_retries=0`) |

The three memory readings measure different things (nvidia-smi includes the CUDA context and
PyTorch's cache; the idle baseline is 91 MiB). See
[evaluation.md §4](evaluation.md#4-time-and-memory-measurement).

More observations (E0):
- Official in-training evaluation, test PSNR: 23.981 at 7k, 25.449 at 30k (`summary.json`,
  `test_evals_from_log`). `metrics.py` gives 25.439 at 30k. The 0.010 dB gap is probably from the
  8-bit PNG round trip; this was not tested.
- Final loss at iteration 30000: L1 0.02323, total 0.03754 (official TensorBoard, `loss.csv`).
  Mean `iter_time` 52.9 ms/iteration (sum 1588 s).
- The training memory peak is near iteration 13.2k, during densification (which ends at 15k).
  After 15k, memory stays at 7541 MiB.
- Per-view test metrics (`per_view.json`, 32 views): PSNR 22.01–27.71 dB, median 25.497,
  sample SD across views (ddof=1) 1.22 dB; SSIM 0.826–0.916; LPIPS 0.100–0.197.

![Per-view PSNR](figures/fig4_E0_psnr_per_view.png)

**Figure 4. E0 (single run): PSNR of the 32 test views, sorted.** From official `per_view.json`
(iteration 30000). Mean 25.439 dB (same as `results.json`), median 25.497 dB, SD across views
(ddof=1) 1.22 dB. The x labels are `render.py` file numbers (00000–00031); the original image
names are in `logs/train/E0_truck_default/test_views.txt`. The three coloured points are the
views shown in Figure 5: best 00009, closest to the median 00016, worst 00027.

![Render vs GT](figures/fig5_E0_render_vs_gt.png)

**Figure 5. E0 (single run): render (left) vs ground truth (right) for the best, median and
worst test views.** Both columns are the PNGs written by the official `render.py` at iteration
30000, copied unprocessed. Metrics from `per_view.json`. In the worst view, 00027 (22.01 dB), two
things visibly cost the most: (1) pedestrians behind the truck that appear in the GT are missing
from the render or only a blur; (2) reflections of trees and sky in the cab windows do not match
the GT. Truck body and ground look as good as in other views. This is a visual judgement; the
error was not split by region.

## 3. Comparison with the paper

**Table 2. *truck*, single scene.** Paper numbers: [reference/paper_3dgs_tables.md](reference/paper_3dgs_tables.md)
(arXiv:2308.04079v1, appendix D, Tables 8 / 7 / 9 on page 14; Table 1 on page 8; PDF sha256 recorded there).

| | Scene | PSNR ↑ | SSIM ↑ | LPIPS ↓ |
|---|---|---|---|---|
| This reproduction, E0 (30k, single run) | truck | 25.439 | 0.8808 | 0.1433 |
| Paper 3DGS "Ours-30k" | truck | 25.187 | 0.879 | 0.148 |
| Difference (ours − paper) | | +0.252 | +0.002 | −0.005 |
| *For reference only: paper Table 1 "Ours-30K"* | *T&T mean of truck + train* | *23.14* | *0.841* | *0.183* |

How to read this:
- Both sides are one run each, on different hardware (RTX 4060 Ti 16GB vs the paper's A6000),
  and with different driver, CUDA and PyTorch versions. The difference shows that the result is in
  the same range, slightly higher. We do **not** attribute it to any single factor, and in
  particular **not to GPU memory capacity**: there is no 24 GB run to compare with.
- +0.252 dB is larger than the same-seed rerun difference in §6 (0.053 dB). With one run against
  one published number, we cannot say whether it is significant.
- The Table 1 row is a two-scene mean. It confirms which per-scene numbers are the paper's
  (see the consistency check in the reference file) and is not compared with our single scene.
- The official project page has no per-scene table; the numbers come from the arXiv PDF.

## 4. Training dynamics (E0)

The vertical lines in Figures 1–3 and 6–7 mark the official default schedule (unchanged): opacity
reset at 3k/6k/9k/12k (`opacity_reset_interval=3000`, only before `densify_until_iter`) and the
end of densification at 15k.

![Training loss](figures/fig1_E0_train_loss.png)

**Figure 1. E0 (single run): training loss.** Light: per-iteration total loss
(1−λ)·L1 + λ·D-SSIM with λ = 0.2 (official TensorBoard `train_loss_patches/total_loss`). Dark:
moving average over 500 iterations, computed by us; this is not the EMA in the official progress
bar. Log scale. The loss jumps after each opacity reset and then recovers. After 15k,
densification stops and the loss keeps falling slowly. Data: `logs/train/E0_truck_default/loss.csv`.

![Iteration time](figures/fig2_E0_iter_time.png)

**Figure 2. E0 (single run): time per iteration.** Official TensorBoard `iter_time` (CUDA events,
forward pass to end of `loss.backward()`). It does **not** include densification, the optimiser
step, evaluation or saving, so its 30k-iteration sum, 1588 s, is less than the 2583 s training
wall time. Solid line: rolling median over 500 iterations. The y axis is cut at 1.05 × the 99.9th
percentile (76 ms); 11 points above it are not drawn. Before 15k, time per iteration rises with
the number of Gaussians (compare Figure 6). After 15k, the count is fixed and the time slowly
falls. Both are observations; we did not profile the timing. Data: as Figure 1.

![VRAM during training](figures/fig3_E0_vram.png)

**Figure 3. E0 (single run): GPU memory during training (nvidia-smi).** Whole-device
`memory.used`, sampled every 0.5 s, including the CUDA context and PyTorch's cache. Sample times
are mapped to iterations by linear interpolation on the wall_time of the official `iter_time`
events (`scripts/31_vram_by_iter.py`). The 41 samples before iteration 1 or after iteration 30000
have no iteration and are not drawn. Red line: capacity, 16380 MiB. Training peak 8005 MiB
(49%) near iteration 13.2k. The 0.5 s sampling can miss shorter spikes. Torch peaks are in
Table 1. Data: `logs/train/E0_truck_default/vram_by_iter.csv`.

## 5. Evaluation curves (E0b)

E0b is E0 plus `--test_iterations` every 500 iterations (60 points). All values are official
TensorBoard scalars, collected in `logs/train/E0b_truck_curves/eval_tb.csv`.

**Table 3. E0b (single run): Gaussians and test PSNR (32 test views, in-training evaluation).**

| iteration | 500 | 1k | 2k | 3k | 3.5k | 5k | 7k | 10k | 12k | 15k | 20k | 25k | 30k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gaussians | 136,029 | 202,489 | 647,012 | 1,051,692 | 1,017,554 | 1,481,518 | 1,684,297 | 1,882,125 | 2,043,791 | 2,061,681 | 2,061,681 | 2,061,681 | 2,061,681 |
| test PSNR (dB) | 19.37 | 20.93 | 22.13 | 22.65 | 22.12 | 23.44 | 23.98 | 24.41 | 24.68 | 24.83 | 25.15 | 25.26 | 25.40 |

![Gaussians and PSNR](figures/fig6_E0b_gaussians_psnr.png)

**Figure 6. E0b (single run): number of Gaussians and PSNR over iterations.** Top: `total_points`.
Bottom: test PSNR (32 test views) and train PSNR (the official fixed subset of 5 training
views); at 30k, test 25.40 dB and train 27.60 dB. Data: `eval_tb.csv`.

Observations:
1. The number of Gaussians stops changing after 15k (2,061,681). This matches the official default
   `densify_until_iter=15000`.
2. At the first evaluation after each multiple of 3k (3.5k, 6.5k, 9.5k, 12.5k), both the
   number of Gaussians and test PSNR drop, then recover. The timing matches the default
   `opacity_reset_interval=3000`. That link is inferred from the defaults; the log records no
   reset or pruning events.
3. Test PSNR still rises after 15k (+0.57 dB from 15k to 30k) and has not fully levelled off at
   30k. Neighbouring points vary by about ±0.1 dB (e.g. 28k 25.36 → 28.5k 25.26 → 30k 25.40).

## 6. Same-seed rerun (E0 vs E0b)

**Table 4. Final metrics of two runs with identical seed, code, data, split and environment.**
Sources: `outputs/{E0_truck_default,E0b_truck_curves}/{results,per_view}.json`, PLY headers via `summary.json`.

| Metric | E0 | E0b | Mean difference E0b − E0 | Per-view difference: mean ± sample SD (ddof=1, n = 32 views) | Per-view difference range |
|---|---|---|---|---|---|
| PSNR (dB) | 25.4392 | 25.3864 | −0.0528 | −0.0528 ± 0.2264 | [−0.662, +0.549] |
| SSIM | 0.88076 | 0.88065 | −0.00011 | −0.00011 ± 0.00114 | [−0.00219, +0.00250] |
| LPIPS | 0.14329 | 0.14299 | −0.00030 | −0.00030 ± 0.00122 | [−0.00338, +0.00216] |
| Final Gaussians | 2,050,685 | 2,061,681 | +10,996 (+0.54%) | — | — |

- There are only **two runs**. The SD column describes how the difference spreads across the
  32 test views; it is not an estimate of run-to-run variance.
- On PSNR, E0b is higher on 12 views and E0 on 20.
- The per-view PSNR difference (SD 0.23 dB) is much smaller than the spread of PSNR across views
  (SD 1.22 dB).
- The runs are not bit-identical even with the same seed. A known property of the official
  rasteriser is that its backward pass accumulates gradients with atomic adds, in a
  non-deterministic order. That is a likely cause, but we did not verify it. The extra
  evaluations in E0b run under `torch.no_grad()` and draw no random numbers. We do not think
  they changed training, but this was not tested either.

**Not comparable between E0 and E0b** (E0b ran 58 more evaluations):

| | E0 | E0b |
|---|---|---|
| Training wall time | 2583 s | 2769 s |
| `iter_time` sum | 1588 s | 1590 s |
| Peak VRAM, nvidia-smi | 8005 MiB (near 13.2k) | 12281 MiB (near 13.4k) |
| Peak VRAM, torch allocated / reserved | 5377 / 7188 MiB | 10243 / 11964 MiB |

![VRAM E0 vs E0b](figures/fig7_E0_vs_E0b_vram.png)

**Figure 7. E0 vs E0b GPU memory (nvidia-smi), one run each, not directly comparable.**
Measured and mapped to iterations as in Figure 3. After 15k: E0 stays at 7541 MiB. E0b is
8399–11277 MiB between 15k and 16.5k, and 7683–8109 MiB after about 16.5k. These are ranges over
all samples in each iteration interval of `vram_by_iter.csv`. The E0b curve has a saw-tooth shape:
higher memory coincides with the frequent evaluations. **The cause was not determined**; no
isolation experiment was run. This is recorded as an observation only. Both runs stay far below
16380 MiB.

## 7. Verification and audit

**Automatic checks.** Every run above passed all 15 collector checks
([evaluation.md §5](evaluation.md#5-automatic-run-checks)).

**External audit.** The experiment was audited three times by an external reviewer
(`/experiment-audit`, gpt-5.6-sol via Codex, read-only, 2026-11-16): run01 was a full audit;
run02 and run03 were trimmed re-audits of the fixes. The reports are in the project repository:
`3dgs-reproduce/refine-logs/EXPERIMENT_AUDIT.md` (run03, latest), with run01 and run02 next to it.

| Check | Outcome |
|---|---|
| Ground-truth provenance | PASS in all three rounds. The GT images used by `metrics.py` come from the dataset (run01: all 128 GT PNGs of the four runs equal the dataset images pixel for pixel) |
| Score normalisation | PASS: official metrics, no re-normalisation |
| Scope, evaluation type (real GT), split consistency, official code unmodified | PASS |
| No attribution to 16 GB / no causal claim about E0b memory | FAIL in run01, PASS since run02 after rewording |
| Numeric / factual traceability (strict: every factual claim must trace) | **FAIL in all three rounds**. In run03 the reviewer found that every *result* number and unit conversion traces to raw files. The remaining failures are in *process records* (progress log and audit report wording, self-test claims without saved output) |

Summary: the core checks all passed, and all result numbers trace to raw files. The strict
traceability check still fails on process records. After run03, those process-record items were
fixed, but at the user's decision there was no fourth audit, so the fixes are **not re-audited**.
Open items are listed in `EXPERIMENT_AUDIT.md`, section "Fix status": weak checks in the helper
script `analysis/check_audit_fixes.py`, which is a tool and not evidence for any result. The
optional item "put the paper excerpt and sha256 in the repository" was done afterwards, in
[reference/paper_3dgs_tables.md](reference/paper_3dgs_tables.md). It has not been audited either.

## 8. Raw files

| What | Where (this host) |
|---|---|
| Metrics | `outputs/<run>/results.json`, `per_view.json` |
| Collected summary, all checks | `logs/train/<run>/summary.json`, `run_meta.json` |
| Console logs | `logs/train/<run>/{wrapper,train,render,metrics}.log` |
| Curves | `logs/train/<run>/{loss,loss_ema,eval,eval_tb,vram,vram_by_iter}.csv` |
| Torch memory peaks | `outputs/<run>/_wrap/<stage>_torch_mem.json` |
| Split | `outputs/SPLIT_truck_llffhold8.txt`, `logs/train/<run>/test_views.txt` |
| Renders, point clouds | `outputs/<run>/{test,train}/ours_30000/`, `outputs/<run>/point_cloud/` (on this host only) |
| Figures | `docs/figures/`. They are generated by `3dgs-reproduce/figures/gen_fig*.py` in the project repository (PNG, 300 dpi), which reads only the mirrored raw files. Figure 5's three render/GT pairs were copied from this host to `3dgs-reproduce/figures/data/E0_views/` |
| Analysis | `3dgs-reproduce/refine-logs/RESULTS_ANALYSIS.md`, `RESULTS_TABLE.md`; `3dgs-reproduce/analysis/` |
