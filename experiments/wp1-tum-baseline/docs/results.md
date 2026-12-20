# Results: WP1 baselines on TUM RGB-D fr3/long_office_household

Three 30k-iteration runs of Nerfstudio 1.1.5 `splatfacto` (gsplat 1.4.0) on split A (32 test views), all from
ground-truth poses and the original images:

- **B0**: RGB only, splatfacto defaults;
- **B0b**: the same command as B0, same seed, run again (one sample of the run-to-run noise, called ε);
- **B1**: B0 plus one sensor-depth L1 loss term (`splatfacto-depth-wp1`, weight 0.2, see the plan §7).

**Every numeric value in the result tables comes from the three files `logs/train/{B0_A,B0b_A,B1_A}/summary.json`**
(differences are computed from the unrounded values). Other facts come from other files: the date, the image size
and the protocol constants from `depth_metrics.json` and `render_export.json` of each run, the software versions
and the configuration from `run_meta.json` and `config.yml`, and the gates and thresholds from `collect_run.py`
and `tum_lib.py`. The smoke runs (1000 steps) only show that the pipeline runs
and are excluded from the main result tables. How the numbers are produced: [evaluation.md](evaluation.md); data, split and point cloud:
[data.md](data.md). Paths are relative to `/home/ryan/ws/vamr/wp1`.

All run checks C01–C20 passed in all three runs (C19 applies to B1 only), so every number below counts.

## 1. Rendering (main table, unified evaluation)

Official 3DGS `metrics.py`, LPIPS with VGG, GT = byte copy of the source PNGs, 32 test views at 640×480.

| | B0 | B0b | B1 |
|---|---|---|---|
| PSNR (dB) | 23.349 | 23.309 | 23.316 |
| SSIM | 0.7980 | 0.7984 | 0.7999 |
| LPIPS-VGG | 0.2415 | 0.2411 | 0.2404 |

**ε and B1 − B0** (ε is the difference of one same-seed rerun, not a variance or a confidence interval):

| | ε = B0b − B0 (one rerun) | B1 − B0 |
|---|---|---|
| PSNR (dB) | −0.041 | −0.033 |
| SSIM | +0.0004 | +0.0018 |
| LPIPS-VGG | −0.0004 | −0.0011 |

- The PSNR difference B1 − B0 (−0.033 dB) is smaller in magnitude than one rerun's difference (−0.041 dB).
- The SSIM and LPIPS differences B1 − B0 (+0.0018, −0.0011) are larger in magnitude than one rerun's
  (+0.0004, −0.0004); all of them are in the third decimal place or below.

## 2. Depth (test frames only, metres)

Agreement of the rendered **expected z-depth** with the Xtion **sensor depth** of the 32 test frames, frame mean,
on valid pixels (GT > 0, 0.1–5.0 m, alpha ≥ 0.5, finite prediction; the valid fraction is relative to all image
pixels). The median GT depth, the median rendered depth and the valid
pixel fraction are given with the metrics.

| | B0 | B0b | B1 |
|---|---|---|---|
| L1 (m) | 0.1258 | 0.1230 | 0.0441 |
| AbsRel | 0.0665 | 0.0653 | 0.0258 |
| RMSE (m) | 0.2865 | 0.2703 | 0.1411 |
| δ<1.25 | 0.9234 | 0.9222 | 0.9862 |
| valid pixel fraction, mean | 0.7969 | 0.7969 | 0.7969 |
| valid pixel fraction, min | 0.6356 | 0.6356 | 0.6356 |
| median GT depth (m) | 1.6795 | 1.6795 | 1.6795 |
| median rendered depth (m) | 1.6635 | 1.6590 | 1.6957 |

| | ε = B0b − B0 (one rerun) | B1 − B0 |
|---|---|---|
| L1 (m) | −0.0028 | −0.0817 |
| AbsRel | −0.0012 | −0.0407 |
| RMSE (m) | −0.0162 | −0.1454 |
| δ<1.25 | −0.0012 | +0.0628 |
| median GT depth (m) | +0.0000 | +0.0000 |
| median rendered depth (m) | −0.0046 | +0.0321 |

- For L1, AbsRel, RMSE, δ < 1.25 and the median rendered depth, the B1 − B0 difference is larger in magnitude than
  one rerun's difference (L1: −0.0817 m vs −0.0028 m; RMSE: −0.1454 m vs −0.0162 m). The median GT depth and the
  valid pixel fraction do not change in either comparison.
- The valid pixel fraction (0.7969 on average, 0.6356 in the worst frame) and the median GT depth are the same in
  all three runs.
- These numbers measure agreement with the sensor depth, not geometric error (there is no mesh). B1 is trained on
  the sensor depth of the training frames, i.e. on the same kind of signal these metrics compare against. The
  difference B1 − B0 is therefore described only; it is not evidence of more accurate geometry.

## 3. Cost

| | B0 | B0b | B1 |
|---|---|---|---|
| training wall time (s) | 526.6 | 528.1 | 568.4 |
| TB Train Total (s) | 519.5 | 521.1 | 561.3 |
| sum of per-step times (s) | 418.7 | 419.6 | 458.8 |
| peak memory, training, nvidia-smi (MiB) | 1,649 | 1,611 | 1,579 |
| torch peak allocated, training (MiB) | 973.2 | 978.4 | 981.9 |
| torch peak reserved, training (MiB) | 1,344.0 | 1,306.0 | 1,274.0 |
| final Gaussians | 233,362 | 233,899 | 242,019 |

| | ε = B0b − B0 (one rerun) | B1 − B0 |
|---|---|---|
| training wall time (s) | +1.5 | +41.8 |
| TB Train Total (s) | +1.6 | +41.8 |
| sum of per-step times (s) | +0.9 | +40.1 |
| peak memory, training, nvidia-smi (MiB) | −38 | −70 |
| torch peak allocated, training (MiB) | +5.2 | +8.7 |
| torch peak reserved, training (MiB) | −38.0 | −70.0 |
| final Gaussians | +537 | +8,657 |

- B1's training wall time is 41.8 s (+7.9 %) longer than B0's; one rerun changed it by 1.5 s.
- The peak-memory differences B1 − B0 (−70 MiB in nvidia-smi and in torch reserved memory) are of the same order
  as one rerun's (−38 MiB).
- B1 ends with 8,657 more Gaussians than B0; one rerun differed by 537.

## 4. B1 depth-loss record

From B1's `summary.json` (C19). The window means are recorded only for the 30k run (the trend check of plan
revision R2 applies to the smoke run).

| | value |
|---|---|
| depth_loss mean, steps 0–99 | 0.0119 |
| depth_loss mean, steps 29,900–29,999 | 0.0035 |
| G1: step-0 main_loss, B1 vs reference, absolute difference | 3.8e-9 |

## 5. Consistency checks per run (selected)

| | B0 | B0b | B1 |
|---|---|---|---|
| C13: unified − ns-eval PSNR (dB) | −0.0013 | −0.0013 | −0.0012 |
| C16: median rendered / median GT | 0.985 | 0.984 | 1.002 |
| C17: small-transform render, mean PSNR (dB) | 14.7 | 14.8 | 14.8 |

C13 compares the two PSNR implementations on the same GT pixels (gate 0.05 dB); C16 is a unit detector (gate
0.5–2.0); C17 shows that the alignment hook is effective (gate < 40 dB; the identity transform gave byte-identical
renders and identical metrics in all three runs).

## 6. Appendix: nerfstudio's own `ns-eval`

Not comparable with §1 for LPIPS (AlexNet instead of VGG); never mixed with the main table.

| | B0 | B0b | B1 |
|---|---|---|---|
| PSNR (dB) | 23.351 | 23.310 | 23.317 |
| SSIM | 0.7983 | 0.7988 | 0.8002 |
| LPIPS-AlexNet | 0.1900 | 0.1892 | 0.1900 |
| fps | 135.8 | 134.5 | 131.9 |

## 7. Limitations

1. **One sequence, one split, one seed, one rerun.** ε is one sample of the run-to-run noise; statements about
   B1 − B0 use only "larger / smaller than one rerun's difference". ε is not a noise floor, not a variance,
   not a confidence interval and not a threshold for significance.
   The test views were also monitored during training: `val_filenames` equals `test_filenames`, and all 32 test
   views were evaluated every 1000 training steps. These numbers were not used to select a checkpoint, a model or a
   hyper-parameter (only the last checkpoint is kept), but the test split was monitored, not untouched.
2. **Sensor depth is not ground truth**, and B1 is supervised with it (§2). The rendered depth is the expected
   depth, not the median depth.
3. **D04 is record only (plan revision R1).** The back-projection consistency check (two frames back-projected
   with their ground-truth poses must coincide) failed its frozen gate on this sequence and was turned into a
   recorded measurement after the numbers were seen ([data.md §8](data.md#8-m-data-checks-d01d08-and-what-they-showed)).
   Pose convention and depth units are covered by other checks (D03, the M0a depth-unit check with its 1e-3
   negative control, C16), but **no check directly shows that the poses and the depth agree to within 2 cm**, and
   the check has no reliable power for pose errors of about 5°. All results above inherit this limitation: they
   rest on the ground-truth poses being consistent with the depth to the degree those other checks show.
4. The principal point is used as published (OpenCV convention), 0.5 px from nerfstudio's convention
   ([data.md §2](data.md#2-formats-and-intrinsics)).
5. No comparison with other papers or with the truck experiments is made: different data, protocol and metric code.

## 8. Figures

The figures and their generating scripts are in the project repository (`wp1-tum-baseline/figures/`, with
`FIGURES.md`). Every measured number in these captions is computed by those scripts from the run files named there,
and `scripts/results_check.py` (project repository) recomputes them independently; display choices (the 500-step
moving mean, the colour cap at the 99th percentile, the view-selection rule) are stated as such. All runs are single
runs (B0b is one same-seed rerun of B0); no variance is estimated.

![Test views: RGB and depth error](figures/fig1_views_rgb_depth.png)

**Figure 1.** Three of the 32 test views, chosen by B0's per-view PSNR (official `metrics.py`): the highest
(`rgb/1341848045.306816.png` = render `00023.png`, 26.347 dB), the one closest to the median of the 32 values
(`rgb/1341848000.426772.png` = `00007.png`, 23.591 dB; median 23.584 dB; the two middle views, `00007.png` and
`00029.png` at 23.577 dB, are equally close and the lower render index was taken) and the lowest
(`rgb/1341848003.310739.png` = `00008.png`, 19.681 dB). The rule uses B0 only. Columns: GT (byte copy of the source
PNG), the B0 and B1 renders with that view's PSNR / SSIM / LPIPS-VGG, the Xtion sensor depth (0 to 5 m; grey = no
measurement), and |rendered expected depth − sensor depth| of B0 and B1 in metres with that frame's L1, AbsRel and
valid-pixel fraction. Grey in the error maps = pixels the depth metric excludes (no sensor depth, outside 0.1–5.0 m,
alpha < 0.5). One colour scale for all six error maps, capped at the 99th percentile of their valid pixels
(1.455 m). The views are chosen by the result, so they show extremes, not typical behaviour. Depth errors are
agreement with the sensor, not geometric error, and B1 was trained on the sensor depth of the training frames.

![Per-frame PSNR and depth L1](figures/fig2_per_frame_psnr_depth.png)

**Figure 2.** Per test frame (x: index in the split file, which is time order): top, PSNR (official `metrics.py`)
and depth L1 (metres, valid pixels) of B0, B0b and B1; bottom, the per-frame differences B0b − B0 (open markers,
one same-seed rerun) and B1 − B0 (filled). PSNR: B0b − B0 ranges from −0.644 to +0.296 dB (mean |Δ| 0.117 dB);
B1 − B0 ranges from −0.740 to +0.803 dB (mean |Δ| 0.178 dB) and is positive in 16 and negative in 16 frames.
Depth L1: B0b − B0 ranges from −0.046 to +0.035 m; B1 − B0 is negative in all 32 frames (−0.335 to −0.013 m).
The rerun curve shows how far single frames move between two runs of the same command; it is one sample, not a
confidence band.

![Training curves](figures/fig3_training_curves.png)

**Figure 3.** Training curves from TensorBoard (logged every 10 steps), centred moving mean over 500 steps (display
only). Top: `main_loss`, splatfacto's L1 + SSIM image term, defined identically in all three runs (B1's depth term
is not included); log scale. Middle: number of Gaussians; all runs start from the same 300,000-point initial cloud,
the large drops (between steps 600–610, 6400–6410, 9400–9410 and 12400–12410) happen at refinement callbacks, and the
count does not change after step 14,910; final 233,362 (B0), 233,899 (B0b), 242,019 (B1). Bottom: B1's
`depth_loss` (already multiplied by the weight 0.2; light = every 10 steps, dark = moving mean), log scale; mean
0.0119 over steps 0–99 and 0.0035 over steps 29,900–29,999. Dotted lines: resolution steps from `config.yml`
(`num_downscales: 2`, `resolution_schedule: 3000`, i.e. steps 3000 and 6000); dashed: `stop_split_at: 15000`. Each
step uses one random training image, so single logged values scatter strongly.

![GPU memory during training](figures/fig4_vram_b0_b0b_b1.png)

**Figure 4.** Whole-card GPU memory during the training stage of B0, B0b and B1 (nvidia-smi, 500 ms sampling; time
from the start of the training stage, which includes building the datamanager). Dashed: torch
`max_memory_reserved` of the training process (one scalar; when it occurred is not recorded). Dotted: idle baseline
(91 MiB). ▼: the highest nvidia-smi sample (B0 1649 MiB at 76.0 s, B0b 1611 MiB at 104.0 s, B1 1579 MiB at
129.0 s). The two measures differ: nvidia-smi counts the whole card (including the CUDA context and memory outside
PyTorch's allocator), torch reports the allocator's maximum at an unrecorded moment. The highest nvidia-smi sample of
each run lies above the dashed line, but the samples fall on both sides of it (below it: 742 of 1053 samples in B0,
127 of 1057 in B0b, 57 of 1137 in B1). The training stage includes nerfstudio's default
in-training evaluations (one test view every 100 steps, all 32 every 1000 steps). The peak differences
B0b − B0 (−38 MiB) and B1 − B0 (−70 MiB) are of the same order, so no memory cost is attributed to the depth term.
