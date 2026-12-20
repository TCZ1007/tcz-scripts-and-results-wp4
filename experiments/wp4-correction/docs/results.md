# WP4 round 1: results (validation, tool)

Status 2026-12-13. This document covers WP4 round 1 of `实验计划.md`, run on tool. Each run trained one of the corrections, or re-scored a WP2 run, on the WP2 v2 degradations. Only the levels next to WP2's critical points were run.

The analysis applies the rules that were fixed before any result. The decision numbers at the top of `analyze.py` are unchanged:
- `MIN_ADV` = 0.2 dB;
- `SIDE` = −0.1 dB;
- `COLLAPSE` = 1.0 dB;
- `ATE_MARGIN` = 0.2 cm;
- `N_BOOT` = 2000.

All numbers are on the validation views. The test views were not opened. All times are CET.

**Main score: localw PSNR.** The main report is `outputs/report_v2_localw/`: k0 + k1, 224 runs, 17 cells judged. The folder `outputs/report_v2/` holds the same runs judged with analyze.py's default score, local; it is the secondary score here. The folder `outputs/report_v1_localw/` is k0 only (116 runs). It is used only in §2.3, to show which decisions changed when the second seed came in.

## 1. Run set and scores

The main queue (s04) ran from 2026-12-12 14:25 to 2026-12-13 16:34, with a user pause from 17:16 to 19:03 (`refine-logs/orchestration/s04_report.md`). Before it, s03 ran the stage-A controls and the B0 clean re-scores (first result 2026-12-12 12:45, `refine-logs/orchestration/s03_report.md`).
- **Runs:** 240 runs, all ok, no retry. That is 120 trainings (stage A 4, C1 34, C2 26, D 56) and 120 re-scores of WP2 runs (B0 72, B1 48).
- **Report v2:** 224 runs. It leaves out the 4 stage-A control retrains (WP2's own run is used for those keys) and WP2's clean k2–k4 seed-spread runs (12).
- **Seeds:** noise L5 and stride L2 were run with k0 only. Every other cell has two seeds.

| method | what it learns | role |
|---|---|---|
| fixed | nothing (WP2's run, re-scored) | baseline |
| so3 | per-frame pose, learning rate 1e-4 (WP2's run, re-scored) | WP2's pose-optimisation arm |
| so3hi | per-frame pose, learning rate 1e-3 | ablation |
| exp | per-frame linear exposure gain (`exp_linear`) | ablation |
| so3hi+exp | so3hi + exp (`so3hi_exp_linear`) | **main method** |
| so3hi+exp+blur | main method + motion-blur model (`so3hi_exp_blur`) | ablation |

Scores, as fixed in the plan (§5) and in `analyze.py`:
- **localw:** the held-out view's pose is registered with the corrections of about 5 neighbouring training frames.
- **local:** the same with 2 neighbours.
- **tto:** test-time pose optimisation on the held-out image; an upper bound, not used for any decision. Only the pose is optimised (200 Adam steps, learning rate 1e-3, from the aligned pose, map frozen); the exposure gain stays at the value interpolated from the training frames. The setup's score table says "pose (and gain)"; the frozen evaluator (`robust3dgs/wp2/evaluate.py`, byte-identical to the va bundle) optimises the pose only.
- **aligned:** the protocol used in WP2, kept for the comparison with WP2.
- **LPIPS:** lower is better.
- **ATE:** the corrected training poses against the ground truth, translation only, in cm (`../WP4_formal_20261211/实验设置.md`, score table).

How to read the tables:
- "Gain over fixed" = method − fixed. It is paired per held-out view, averaged over the seeds, then over the two scenes (fr1/desk, fr3/long_office_household).
- "Loss from own clean" = the method's own clean score minus its score at the level.

## 2. Winner per degradation and level (localw)

**Rule (`analyze.py`).** Method A beats method B if three things hold:
- A leads by ≥ 0.2 dB;
- A leads in every (scene, seed);
- A leads in both scenes.

All methods the best method does not beat are tied with it. A tie goes to the method with the fewest parameters, in the order fixed, exp, so3, so3hi, so3hi+exp, so3hi+exp+blur.

How `analyze.py` applies the rule: it compares the methods on the (scene, seed) pairs that every method of the cell has; "leads in every (scene, seed)" means that the mean over the views of A − B is positive in each pair; methods with the same number of parameters (so3 and so3hi) keep the order above. The 95% interval is a bootstrap of the winner − fixed mean (seeds resampled within each scene, then views within each seed, `N_BOOT` draws); the decision itself does not use it.

**Table columns.**
- "tied with" = the tie set.
- "winner > fixed in (scene, seed)" counts the (scene, seed) pairs in which the winner is above fixed.
- The four per-pair values follow in the next two columns.
- The last two columns are the local winner and its gain (`report_v2/winners.csv`).

Source: `report_v2_localw/winners.csv` (winner, gain, 95% bootstrap interval, note) and `cells.csv` (per-pair values).

<!-- check:winners -->
| cell | winner | gain over fixed (dB) | 95% CI | tied with | winner > fixed in (scene, seed) | fr1 k0 / k1 | fr3 k0 / k1 | local winner | local gain (dB) |
|---|---|---|---|---|---|---|---|---|---|
| clean | so3hi+exp | +1.09 | 0.86 – 1.33 | — | 4/4 | +1.23 / +1.23 | +0.90 / +0.99 | so3 | +0.61 |
| pose_rot L3 | so3hi | +1.56 | 1.30 – 1.81 | so3hi, so3hi+exp | 4/4 | +1.99 / +2.06 | +1.03 / +1.16 | so3hi | +1.81 |
| pose_rot L4 | so3hi+exp | +5.18 | 4.76 – 5.59 | — | 4/4 | +5.79 / +5.81 | +4.47 / +4.67 | so3hi+exp | +5.72 |
| pose_rot L5 | so3hi+exp | +7.74 | 7.27 – 8.22 | — | 4/4 | +7.24 / +7.06 | +8.41 / +8.26 | so3hi+exp | +8.03 |
| pose_trans L3 | so3hi | +1.22 | 0.98 – 1.48 | so3hi, so3hi+exp | 4/4 | +1.32 / +1.24 | +1.24 / +1.09 | so3 | +1.32 |
| pose_trans L4 | so3 | +3.60 | 3.19 – 4.03 | so3, so3hi, so3hi+exp | 4/4 | +3.08 / +3.40 | +3.98 / +3.95 | so3 | +4.10 |
| pose_trans L5 | so3hi+exp | +8.19 | 7.73 – 8.63 | — | 4/4 | +8.30 / +8.17 | +8.08 / +8.21 | so3hi+exp | +8.39 |
| drift_scale L3 | so3hi+exp | +1.08 | 0.86 – 1.33 | — | 4/4 | +1.25 / +1.24 | +1.01 / +0.82 | so3hi+exp | +0.80 |
| drift_scale L4 | so3hi+exp | +1.01 | 0.80 – 1.22 | — | 4/4 | +1.30 / +1.26 | +0.72 / +0.77 | so3 | +0.54 |
| drift_yaw L3 | so3 | +0.79 | 0.54 – 1.02 | so3, so3hi+exp | 4/4 | +1.10 / +1.01 | +0.39 / +0.64 | so3 | +0.53 |
| drift_yaw L4 | so3hi+exp | +1.42 | 1.18 – 1.68 | — | 4/4 | +1.72 / +1.66 | +1.26 / +1.05 | so3hi+exp | +1.15 |
| blur L5 | so3hi+exp | +1.04 | 0.85 – 1.24 | — | 4/4 | +1.26 / +1.24 | +0.79 / +0.86 | so3hi+exp | +0.79 |
| blur L6 | so3hi+exp | +0.94 | 0.76 – 1.11 | so3hi+exp, so3hi+exp+blur | 4/4 | +1.09 / +1.11 | +0.79 / +0.76 | so3hi+exp | +0.73 |
| exposure L4 | so3hi+exp | +1.90 | 1.61 – 2.22 | — | 4/4 | +1.97 / +2.01 | +2.00 / +1.61 | so3hi+exp | +1.62 |
| exposure L5 | so3hi+exp | +4.24 | 3.72 – 4.78 | — | 4/4 | +3.50 / +3.70 | +5.20 / +4.55 | so3hi+exp | +3.95 |
| noise L5 | so3hi+exp | +1.41 | 1.16 – 1.66 | — | 2/2 | +1.45 | +1.38 | so3hi+exp | +1.23 |
| stride L2 | so3hi+exp | +0.67 | 0.40 – 0.92 | — | 2/2 | +0.40 | +0.94 | so3hi+exp | +1.24 |

**What the table shows.**
- **Every winner is above fixed** in every (scene, seed). That is 4/4 in each two-seed cell and 2/2 in noise L5 and stride L2, which have one seed.
- **The main method so3hi+exp is the clear winner** in 12 of the 17 cells, clean included (shown in bold in `report_v2_localw/report.md`). It is also the best-scoring method in all 17 cells (`best` column of `winners.csv`).
- **The other 5 cells are ties:** pose_rot L3, pose_trans L3, pose_trans L4, drift_yaw L3 and blur L6. In each, the winner is the method in the tie with the fewest parameters: so3hi, so3 or so3hi+exp.
- **pose_trans L3.** so3hi is the tie winner. The main method beats so3 there: +0.21 dB, positive in all four (scene, seed). But it does not beat so3hi. So so3 is out of the tie, although so3hi − so3 is only +0.01 dB (§2.1).

<!-- fig:fig_winners -->
![Winner per cell and its localw gain over fixed](figures/fig_winners.png)

**Figure `fig_winners`.** The winner of each cell (`report_v2_localw/winners.csv`) and its localw gain over fixed. Bar: the gain, averaged over seeds, then scenes; its colour is the winner; the line is the 95% bootstrap interval. Dots: the winner minus fixed in each (scene, seed); circle fr1, square fr3, filled k0, open k1. Hatched bars are the 5 ties: the bar shows the tie's simplest method, the label gives the tie set, and the open diamond marks so3hi+exp, the best-scoring method, where it is not the bar's method. Dashed outline: noise L5 and stride L2, one seed (k0) each.
<!-- /fig -->

### 2.1 Differences below 0.3 dB, and stage E

This table lists every pair of methods that differ by less than 0.3 dB in localw, averaged over the two seeds: **22 pairs**. Each difference is the scene mean of A − B. Source: `refine-logs/orchestration/s04_stageE_candidates_report_v2.csv`, recomputed from `report_v2_localw/cells.csv`.

<!-- check:ties -->
| cell | A | B | A − B k0 | A − B k1 | mean | winner / best | rule (§2) |
|---|---|---|---|---|---|---|---|
| blur L5 | so3hi+exp+blur | so3hi+exp | -0.263 | -0.268 | -0.266 | so3hi+exp / so3hi+exp | best wins |
| blur L6 | so3hi+exp+blur | so3hi+exp | +0.003 | -0.054 | -0.026 | so3hi+exp / so3hi+exp | tie |
| clean | exp | fixed | +0.232 | +0.330 | +0.281 | so3hi+exp / so3hi+exp | not compared |
| clean | so3 | so3hi | +0.036 | +0.318 | +0.177 | so3hi+exp / so3hi+exp | not compared |
| clean | so3 | so3hi+exp+blur | +0.239 | +0.196 | +0.218 | so3hi+exp / so3hi+exp | not compared |
| clean | so3 | so3hi+exp | -0.216 | -0.221 | -0.218 | so3hi+exp / so3hi+exp | best wins |
| clean | so3hi | so3hi+exp+blur | +0.204 | -0.122 | +0.041 | so3hi+exp / so3hi+exp | not compared |
| drift_scale L3 | so3 | so3hi+exp | -0.209 | -0.244 | -0.226 | so3hi+exp / so3hi+exp | best wins |
| drift_scale L4 | so3 | so3hi+exp | -0.268 | -0.181 | -0.225 | so3hi+exp / so3hi+exp | best wins |
| drift_yaw L3 | so3 | so3hi+exp | -0.295 | -0.086 | -0.191 | so3 / so3hi+exp | tie |
| drift_yaw L4 | so3 | so3hi+exp | -0.293 | -0.250 | -0.271 | so3hi+exp / so3hi+exp | best wins |
| pose_rot L3 | so3 | so3hi | -0.171 | -0.035 | -0.103 | so3hi / so3hi+exp | not compared |
| pose_rot L3 | so3 | so3hi+exp | -0.367 | -0.227 | -0.297 | so3hi / so3hi+exp | best wins |
| pose_rot L3 | so3hi | so3hi+exp | -0.196 | -0.193 | -0.195 | so3hi / so3hi+exp | tie |
| pose_rot L4 | so3 | so3hi | +0.157 | -0.012 | +0.072 | so3hi+exp / so3hi+exp | not compared |
| pose_rot L4 | so3 | so3hi+exp | -0.247 | -0.293 | -0.270 | so3hi+exp / so3hi+exp | best wins |
| pose_trans L3 | so3 | so3hi | -0.005 | -0.013 | -0.009 | so3hi / so3hi+exp | not compared |
| pose_trans L3 | so3 | so3hi+exp | -0.246 | -0.169 | -0.208 | so3hi / so3hi+exp | best wins |
| pose_trans L3 | so3hi | so3hi+exp | -0.241 | -0.156 | -0.199 | so3hi / so3hi+exp | tie |
| pose_trans L4 | so3 | so3hi | -0.229 | +0.010 | -0.110 | so3 / so3hi+exp | tie |
| pose_trans L4 | so3 | so3hi+exp | -0.418 | -0.020 | -0.219 | so3 / so3hi+exp | tie |
| pose_trans L4 | so3hi | so3hi+exp | -0.189 | -0.030 | -0.109 | so3 / so3hi+exp | tie |

**These pairs are close, not decided by their difference.** The column "rule" gives what the rule of §2 decided for each pair. The rule compares the best-scoring method with each other method only. Of the 22 pairs:
- **tie (7):** both methods are in the cell's tie set; neither beats the other. These pairs make up the 5 tie cells of §2.
- **best wins (8):** the best-scoring method beats the other method under the rule (lead ≥ 0.2 dB and positive in every (scene, seed)), although the mean difference is below 0.3 dB.
- **not compared (7):** neither method is the best-scoring one and the two are not both in the tie set, so the rule decides nothing between them.

All of these rest on two seeds.

**Stage E was not run.** Stage E is a third repeat (k2) on the cells where such a pair decides the conclusion. On 2026-12-13 the user decided to write the results first and to decide k2 together with the round-2 plan (`实验计划.md` §7). So every statement in this document that depends on one of these 22 pairs rests on two seeds.

<!-- fig:fig_ties -->
![The 22 method pairs below 0.3 dB, k0 and k1](figures/fig_ties.png)

**Figure `fig_ties`.** The 22 pairs of the table above. Each row is A − B in localw, as the mean over the two scenes: filled circle k0, open square k1, black bar the mean of the two. Dashed lines: ±0.2 dB (`MIN_ADV`). Dotted lines: ±0.3 dB, the limit of this list. Grey bands: ±0.1 and ±0.15 dB, the size of the difference between the two hosts for the same seed (s03 controls, §10). The dashed lines are a guide only: the rule of §2 uses the mean over both seeds and the sign in every (scene, seed), and compares the best-scoring method with each other method only (column "rule" of the table).
<!-- /fig -->

### 2.2 localw versus local: the winners differ in 3 cells

The two scores pick different winners in 3 of the 17 cells. In all three, the local winner is so3 (WP2's own pose arm) inside a tie. The main method stays the best-scoring method under both scores. This document uses localw, as fixed in the plan (§5, §8).

<!-- check:localdiff -->
| cell | localw winner | localw tied with | localw gain (dB) | local winner | local tied with | local gain (dB) |
|---|---|---|---|---|---|---|
| clean | so3hi+exp | — | +1.09 | so3 | so3, so3hi+exp | +0.61 |
| pose_trans L3 | so3hi | so3hi, so3hi+exp | +1.22 | so3 | so3, so3hi, so3hi+exp | +1.32 |
| drift_scale L4 | so3hi+exp | — | +1.01 | so3 | so3, so3hi+exp | +0.54 |

### 2.3 v1 (k0 only) → v2 (k0 + k1)

With the second seed, 3 of the 17 decisions changed, and in one more cell only the best-scoring method changed (`report_v1_localw/winners.csv` → `report_v2_localw/winners.csv`):
- **pose_trans L3 and drift_yaw L3:** a one-seed clear win of the main method became a tie. The tie goes to the simpler method, so3hi and so3 respectively.
- **pose_trans L4:** it was already a tie in v1, between so3hi and so3hi+exp. In v2 so3 joins the tie, which therefore goes to so3.
- **blur L6 (not a changed decision):** the winner and the tie stay the same. Only the best-scoring method changes, from so3hi+exp+blur to so3hi+exp.

The drift_yaw L3 trajectory flag stays, with the ATE difference going from +1.28 cm to +0.74 cm. All other winners and ties are the same in v1 and v2.

<!-- check:v1v2 -->
| cell | v1 winner | v1 best | v1 tied with | v1 gain (dB) | v2 winner | v2 best | v2 tied with | v2 gain (dB) |
|---|---|---|---|---|---|---|---|---|
| pose_trans L3 | so3hi+exp | so3hi+exp | — | +1.52 | so3hi | so3hi+exp | so3hi, so3hi+exp | +1.22 |
| pose_trans L4 | so3hi | so3hi+exp | so3hi, so3hi+exp | +3.76 | so3 | so3hi+exp | so3, so3hi, so3hi+exp | +3.60 |
| drift_yaw L3 | so3hi+exp | so3hi+exp | — | +1.04 | so3 | so3hi+exp | so3, so3hi+exp | +0.79 |
| blur L6 | so3hi+exp | so3hi+exp+blur | so3hi+exp, so3hi+exp+blur | +0.94 | so3hi+exp | so3hi+exp | so3hi+exp, so3hi+exp+blur | +0.94 |

## 3. Other scores next to the main score

The method rows give the difference to fixed. The fixed rows give fixed's own absolute value: PSNR in dB, LPIPS, ATE in cm. The values are means over seeds, then over scenes, from `report_v2_localw/cells.csv`. For LPIPS and ATE, a negative difference means better than fixed.

<!-- check:scores -->
| cell | method | localw | local | tto | aligned | LPIPS (localw) | ATE (cm) |
|---|---|---|---|---|---|---|---|
| clean | fixed (absolute) | 22.82 | 22.82 | 25.01 | 22.82 | 0.194 | 0.00 |
| clean | exp | +0.28 | +0.28 | +0.39 | -1.62 | -0.007 | +0.00 |
| clean | so3 | +0.87 | +0.61 | +1.81 | -2.21 | -0.041 | +0.74 |
| clean | so3hi | +0.69 | +0.46 | +1.67 | -2.82 | -0.031 | +1.41 |
| clean | so3hi+exp | +1.09 | +0.81 | +2.17 | -3.78 | -0.039 | +1.41 |
| clean | so3hi+exp+blur | +0.65 | +0.35 | +1.78 | -4.09 | -0.039 | +1.37 |
| pose_rot L3 | fixed (absolute) | 22.15 | 21.63 | 23.83 | 22.17 | 0.237 | 0.00 |
| pose_rot L3 | so3 | +1.46 | +1.73 | +2.89 | -1.67 | -0.083 | +0.74 |
| pose_rot L3 | so3hi | +1.56 | +1.81 | +2.93 | -2.27 | -0.076 | +1.44 |
| pose_rot L3 | so3hi+exp | +1.76 | +1.99 | +3.33 | -3.17 | -0.081 | +1.38 |
| pose_rot L4 | fixed (absolute) | 18.66 | 17.85 | 19.52 | 18.66 | 0.374 | 0.00 |
| pose_rot L4 | so3 | +4.91 | +5.44 | +7.07 | +1.90 | -0.214 | +0.99 |
| pose_rot L4 | so3hi | +4.84 | +5.41 | +6.97 | +0.81 | -0.207 | +1.60 |
| pose_rot L4 | so3hi+exp | +5.18 | +5.72 | +7.53 | +0.11 | -0.216 | +1.59 |
| pose_rot L5 | fixed (absolute) | 13.50 | 13.21 | 15.17 | 13.40 | 0.598 | 0.00 |
| pose_rot L5 | so3 | +2.85 | +3.04 | +2.98 | +1.39 | -0.156 | +3.91 |
| pose_rot L5 | so3hi | +7.25 | +7.58 | +7.47 | +1.46 | -0.330 | +5.11 |
| pose_rot L5 | so3hi+exp | +7.74 | +8.03 | +8.14 | +1.41 | -0.349 | +4.95 |
| pose_trans L3 | fixed (absolute) | 22.47 | 22.10 | 24.29 | 22.30 | 0.218 | 0.54 |
| pose_trans L3 | so3 | +1.21 | +1.32 | +2.51 | -1.75 | -0.065 | +0.20 |
| pose_trans L3 | so3hi | +1.22 | +1.33 | +2.43 | -2.31 | -0.057 | +0.83 |
| pose_trans L3 | so3hi+exp | +1.42 | +1.51 | +2.84 | -3.21 | -0.063 | +0.81 |
| pose_trans L4 | fixed (absolute) | 19.98 | 19.20 | 21.06 | 19.77 | 0.328 | 2.33 |
| pose_trans L4 | so3 | +3.60 | +4.10 | +5.68 | +0.66 | -0.171 | -1.52 |
| pose_trans L4 | so3hi | +3.71 | +4.22 | +5.67 | +0.31 | -0.166 | -0.84 |
| pose_trans L4 | so3hi+exp | +3.82 | +4.31 | +5.98 | -0.76 | -0.169 | -0.87 |
| pose_trans L5 | fixed (absolute) | 15.13 | 14.59 | 16.38 | 15.07 | 0.533 | 10.01 |
| pose_trans L5 | so3 | +4.98 | +5.22 | +6.61 | +2.58 | -0.258 | -4.34 |
| pose_trans L5 | so3hi | +7.72 | +7.96 | +9.14 | +3.13 | -0.339 | -6.80 |
| pose_trans L5 | so3hi+exp | +8.19 | +8.39 | +9.74 | +2.66 | -0.358 | -7.19 |
| drift_scale L3 | fixed (absolute) | 22.84 | 22.84 | 25.01 | 22.19 | 0.194 | 0.43 |
| drift_scale L3 | so3 | +0.85 | +0.59 | +1.78 | -1.67 | -0.041 | +0.43 |
| drift_scale L3 | so3hi+exp | +1.08 | +0.80 | +2.18 | -3.34 | -0.039 | +1.24 |
| drift_scale L4 | fixed (absolute) | 22.90 | 22.88 | 25.01 | 18.54 | 0.192 | 1.89 |
| drift_scale L4 | so3 | +0.79 | +0.54 | +1.75 | -0.65 | -0.039 | +0.12 |
| drift_scale L4 | so3hi+exp | +1.01 | +0.73 | +2.13 | -1.25 | -0.037 | +0.89 |
| drift_yaw L3 | fixed (absolute) | 22.85 | 22.85 | 25.04 | 22.50 | 0.193 | 0.38 |
| drift_yaw L3 | so3 | +0.79 | +0.53 | +1.73 | -2.06 | -0.039 | +0.44 |
| drift_yaw L3 | so3hi+exp | +0.98 | +0.70 | +2.06 | -3.60 | -0.036 | +1.15 |
| drift_yaw L4 | fixed (absolute) | 22.43 | 22.43 | 24.50 | 20.31 | 0.202 | 1.59 |
| drift_yaw L4 | so3 | +1.15 | +0.92 | +2.14 | -0.94 | -0.047 | -0.10 |
| drift_yaw L4 | so3hi+exp | +1.42 | +1.15 | +2.58 | -2.15 | -0.046 | +0.48 |
| blur L5 | fixed (absolute) | 23.06 | 23.06 | 25.13 | 23.06 | 0.207 | 0.00 |
| blur L5 | so3hi+exp | +1.04 | +0.79 | +1.95 | -3.71 | -0.038 | +1.38 |
| blur L5 | so3hi+exp+blur | +0.77 | +0.52 | +2.03 | -4.10 | -0.053 | +1.36 |
| blur L6 | fixed (absolute) | 23.04 | 23.04 | 24.87 | 23.04 | 0.229 | 0.00 |
| blur L6 | so3hi+exp | +0.94 | +0.73 | +1.58 | -3.54 | -0.034 | +1.34 |
| blur L6 | so3hi+exp+blur | +0.91 | +0.70 | +2.20 | -3.79 | -0.070 | +1.26 |
| exposure L4 | fixed (absolute) | 21.99 | 21.99 | 23.74 | 21.99 | 0.205 | 0.00 |
| exposure L4 | exp | +1.04 | +1.04 | +1.62 | -0.81 | -0.017 | +0.00 |
| exposure L4 | so3hi+exp | +1.90 | +1.62 | +3.39 | -2.91 | -0.049 | +1.38 |
| exposure L5 | fixed (absolute) | 19.46 | 19.46 | 20.56 | 19.46 | 0.256 | 0.00 |
| exposure L5 | exp | +3.48 | +3.48 | +4.53 | +1.72 | -0.066 | +0.00 |
| exposure L5 | so3hi+exp | +4.24 | +3.95 | +6.19 | -0.51 | -0.097 | +1.39 |
| noise L5 | fixed (absolute) | 19.95 | 19.95 | 21.08 | 19.95 | 0.539 | 0.00 |
| noise L5 | so3hi+exp | +1.41 | +1.23 | +2.17 | -2.07 | -0.137 | +1.32 |
| stride L2 | fixed (absolute) | 20.84 | 20.84 | 22.49 | 20.84 | 0.235 | 0.00 |
| stride L2 | so3hi+exp | +0.67 | +1.24 | +2.55 | -2.46 | -0.053 | +1.33 |

**Reading notes.**
- **tto** is the upper bound with test-time pose optimisation. Every correction gains more there than under localw.
- **aligned is below fixed on clean** for every method that learns poses or exposure, by −1.62 to −4.09 dB, and −3.78 dB for the main method. This is what the protocol predicts (`实验计划.md` §6, clean row); it does not show a worse method. The aligned score renders with the ground-truth poses (plus one global SE(3) alignment) and neutral exposure. It cannot use the per-frame corrections a method has learned (`../WP4_formal_20261211/实验设置.md`, score table). Use aligned only to compare with WP2.
- **LPIPS** agrees in sign with localw in every cell: every correction has a lower LPIPS than fixed.

## 4. Collapse, side effects, drift

**Collapse** means a loss of more than 1 dB from the method's own clean (`COLLAPSE`). The first level that collapses is in the critical-point table in §5.
- **Inside the window, these collapse:** fixed in pose_rot, pose_trans and exposure (from L4, L4 and L5); so3 in pose_rot and pose_trans (L5); so3hi and the main method in pose_rot (L5); fixed and the main method in noise L5 and stride L2.
- **These do not collapse:** so3hi and the main method in pose_trans up to L5, exp and the main method in exposure up to L5, and every method in drift and blur.

**Side effects** are defined as more than 0.1 dB below fixed on clean, or on a degradation the method does not target (`SIDE`). There are **none** in the clean and non-target cells of this round (`report_v2_localw/report.md`, "Side effects": "none"). The lowest gain of each method on its non-target cells is:

<!-- check:side -->
| method | cells outside its target | lowest localw gain over fixed (dB) | at |
|---|---|---|---|
| exp | 1 | +0.28 | clean |
| so3 | 1 | +0.87 | clean |
| so3hi | 1 | +0.69 | clean |
| so3hi+exp | 5 | +0.67 | stride L2 |
| so3hi+exp+blur | 1 | +0.65 | clean |

**Drift.** The flag applies when the winner's ATE exceeds fixed's by more than 0.2 cm (`ATE_MARGIN`). `analyze.py` takes the largest difference over (scene, seed). All four drift cells carry the flag "map better, trajectory worse" (`report_v2_localw/report.md`, Notes).
- **fixed:** it learns no pose correction, so its ATE is that of the drifted training poses against the ground truth. Both its ATE and its aligned loss grow with the level.
- **The main method:** it does not reduce ATE in these four cells. Its mean ATE is above fixed's in all four cells. Its localw loss from clean stays at or below 0.08 dB.

<!-- check:drift -->
| cell | winner | ATE fixed (cm) | ATE so3 (cm) | ATE so3hi+exp (cm) | winner − fixed, max over (scene, seed) (cm) | flag | aligned loss from own clean: fixed / so3 / so3hi+exp (dB) |
|---|---|---|---|---|---|---|---|
| drift_scale L3 | so3hi+exp | 0.43 | 0.86 | 1.67 | +1.68 | map better, trajectory worse | 0.63 / 0.08 / 0.18 |
| drift_scale L4 | so3hi+exp | 1.89 | 2.01 | 2.79 | +1.53 | map better, trajectory worse | 4.28 / 2.72 / 1.74 |
| drift_yaw L3 | so3 | 0.38 | 0.82 | 1.53 | +0.74 | map better, trajectory worse | 0.32 / 0.17 / 0.14 |
| drift_yaw L4 | so3hi+exp | 1.59 | 1.49 | 2.07 | +0.54 | map better, trajectory worse | 2.51 / 1.24 / 0.87 |

<!-- fig:fig_drift -->
![localw gain over fixed against the ATE change, drift cells](figures/fig_drift.png)

**Figure `fig_drift`.** Map against trajectory in the four drift cells, for so3 and so3hi+exp. y: localw gain over fixed. x: ATE minus fixed's ATE. Small markers: each (scene, seed); circle fr1, square fr3, filled k0, open k1. Large markers: the mean over seeds, then scenes. Dashed line and grey area: more than `ATE_MARGIN` = 0.2 cm above fixed's ATE. Every point has a positive gain, and the mean of so3hi+exp lies in the grey area in all four cells: map better, trajectory worse, as a description of the means. The flag of §4 is set from the winner's largest (scene, seed) difference instead, and the winner of drift_yaw L3 is so3.
<!-- /fig -->

## 5. Critical point per method

The critical point is the first level more than 1 dB below the method's own clean (`实验计划.md` §5). The window has only 2–3 levels, so it is given as an interval:
- "L4–L5" = no collapse at L4, collapse at L5;
- "> L5" = no collapse up to the last level run;
- "≤ L5" = already collapsed at the first level run.

Source: the critical-point table of `report_v2_localw/report.md`, with localw loss per level.

<!-- check:critical -->
| kind | method | loss from own clean (localw dB) | critical point |
|---|---|---|---|
| pose_rot | fixed | L3 0.67, L4 4.16, L5 9.31 | L3–L4 |
| pose_rot | so3 | L3 0.08, L4 0.11, L5 7.33 | L4–L5 |
| pose_rot | so3hi | L3 -0.20, L4 0.00, L5 2.75 | L4–L5 |
| pose_rot | so3hi+exp | L3 0.00, L4 0.06, L5 2.66 | L4–L5 |
| pose_trans | fixed | L3 0.35, L4 2.84, L5 7.68 | L3–L4 |
| pose_trans | so3 | L3 0.01, L4 0.11, L5 3.57 | L4–L5 |
| pose_trans | so3hi | L3 -0.18, L4 -0.18, L5 0.65 | > L5 |
| pose_trans | so3hi+exp | L3 0.02, L4 0.11, L5 0.58 | > L5 |
| drift_scale | fixed | L3 -0.02, L4 -0.08 | > L4 |
| drift_scale | so3 | L3 -0.01, L4 0.00 | > L4 |
| drift_scale | so3hi+exp | L3 -0.02, L4 -0.00 | > L4 |
| drift_yaw | fixed | L3 -0.03, L4 0.39 | > L4 |
| drift_yaw | so3 | L3 0.05, L4 0.10 | > L4 |
| drift_yaw | so3hi+exp | L3 0.08, L4 0.05 | > L4 |
| blur | fixed | L5 -0.24, L6 -0.22 | > L6 |
| blur | so3hi+exp | L5 -0.19, L6 -0.08 | > L6 |
| blur | so3hi+exp+blur | L5 -0.36, L6 -0.49 | > L6 |
| exposure | fixed | L4 0.83, L5 3.36 | L4–L5 |
| exposure | exp | L4 0.07, L5 0.16 | > L5 |
| exposure | so3hi+exp | L4 0.02, L5 0.21 | > L5 |
| noise | fixed | L5 2.87 | ≤ L5 |
| noise | so3hi+exp | L5 2.54 | ≤ L5 |
| stride | fixed | L2 1.98 | ≤ L2 |
| stride | so3hi+exp | L2 2.39 | ≤ L2 |

WP2's 1 dB points for fixed and so3 come from WP2's own interpolation on all 6 levels (aligned score, criterion (b)). Sources:
- the points: `../wp2-v2-degradations/refine-logs/EXPERIMENT_RESULTS.md` §4.1 and §4.3 (also in `实验计划.md` §1);
- the intervals of tested levels: the WP2 columns of the critical-point table in `report_v2_localw/report.md`, which `analyze.py` reads from WP2's `levels.csv` (coarse levels only).

The two sources do not agree for so3 in pose_trans on fr1. The interpolated 1 dB point (7.52 cm) lies just above L5 (7.46 cm), but the coarse-level interval is L4–L5. In `data/wp2_window_table.md`, so3's loss at fr1 L5 is 1.01 dB.

<!-- check:wp2crit -->
| kind | WP2 fixed 1 dB point, fr1 / fr3 | fixed interval, fr1 / fr3 | WP2 so3 1 dB point, fr1 / fr3 | so3 interval, fr1 / fr3 | WP4 window |
|---|---|---|---|---|---|
| pose_rot | 0.488° / 0.291° | L3–L4 / L3–L4 | 2.42° / 1.33° | L4–L5 / L4–L5 | L3–L5 |
| pose_trans | 0.638 cm / 0.746 cm | L3–L4 / L3–L4 | 7.52 cm / 3.91 cm | L4–L5 / L4–L5 | L3–L5 |
| drift_scale | 0.405 % / 0.297 % | L3–L4 / L3–L4 | 0.552 % / 0.487 % | L3–L4 / L3–L4 | L3–L4 |
| drift_yaw | 0.0509 °/m / 0.0413 °/m | L3–L4 / L3–L4 | 0.0837 °/m / 0.106 °/m | L3–L4 / L4–L5 | L3–L4 |
| blur | not exceeded up to 0.032 s / 0.0321 s | > L6 / > L6 | — | — | L5–L6 |
| exposure | 0.464 EV / 0.368 EV | L4–L5 / L4–L5 | — | — | L4–L5 |
| noise | 17.9 DN / 15.9 DN | L4–L5 / L4–L5 | — | — | L5 |
| stride | 2.87 / smallest level already > 1 dB | L1–L2 / ≤ L1 | — | — | L2 |

**What moved.**
- **pose_rot:** fixed is critical at L3–L4, as in WP2. so3 is critical at L4–L5, also as in WP2. so3hi and the main method stay critical at L4–L5, so the interval does not move. What changes is the depth of the drop at L5: 2.66 dB for the main method and 2.75 dB for so3hi, against 7.33 dB for so3 and 9.31 dB for fixed.
- **pose_trans:** the main method and so3hi move the critical point past the window (> L5; loss at L5 0.58 and 0.65 dB). fixed is at L3–L4 and so3 at L4–L5.
- **exposure:** exp and the main method move it past the window (> L5). fixed is at L4–L5.
- **drift:** no method collapses in localw inside the window, fixed included. In WP2 the drift critical points are on the aligned score, which does drop (§4).
- **noise, stride:** fixed and the main method both collapse at the only level run. These kinds are not targets of the correction.
- **blur:** PSNR does not drop at the tested L5–L6 for any method, so blur is read by LPIPS (§6).

<!-- fig:fig_loss_vs_clean -->
![Loss from own clean, pose_rot](figures/fig_loss_vs_clean_pose_rot.png)
![Loss from own clean, pose_trans](figures/fig_loss_vs_clean_pose_trans.png)
![Loss from own clean, drift_scale](figures/fig_loss_vs_clean_drift_scale.png)
![Loss from own clean, drift_yaw](figures/fig_loss_vs_clean_drift_yaw.png)
![Loss from own clean, blur](figures/fig_loss_vs_clean_blur.png)
![Loss from own clean, exposure](figures/fig_loss_vs_clean_exposure.png)
![Loss from own clean, noise](figures/fig_loss_vs_clean_noise.png)
![Loss from own clean, stride](figures/fig_loss_vs_clean_stride.png)

**Figures `fig_loss_vs_clean_<kind>`**, one per degradation (pose_rot, pose_trans, drift_scale, drift_yaw, blur, exposure, noise, stride). Loss of each method from its own clean, localw PSNR, per scene: left fr1/desk, right fr3/long_office_household, with the same axes in both panels. x: the level in its physical unit, log scale. Small markers: each seed, as the scene's clean mean minus the run (filled k0, open k1), spread slightly left and right of the level by method so that equal values stay visible; line: the scene mean, at the level. Dashed line: 1 dB (`COLLAPSE`). Stars: WP2's 1 dB points of fixed (black) and so3 (blue), interpolated by WP2 on its own levels with the aligned score (criterion (b)). They come from a different score than the y axis and only mark where WP2 crossed 1 dB; the box in each panel gives their values. For blur, WP2's fixed did not reach 1 dB up to L6; for stride on fr3, its smallest level was already above 1 dB. In pose_trans on fr1, the so3 point (7.52 cm) lies just above L5 (7.46 cm), although the coarse-level interval is L4–L5 (so3 loss at L5 1.01 dB, aligned), as noted above. noise and stride have k0 only.
<!-- /fig -->

## 6. Blur (LPIPS, sharpest third of the views)

As planned (§5, last point), blur is read mainly by LPIPS and by the sharpest third of the held-out images.

How much LPIPS (local) and localw PSNR get worse from each method's own clean. Source: `cells.csv`.

<!-- check:blurlpips -->
| method | blur L5: LPIPS (local) worse than own clean | blur L6 | blur L5: localw PSNR loss (dB) | blur L6 |
|---|---|---|---|---|
| fixed | +0.013 | +0.035 | -0.24 | -0.22 |
| so3hi+exp | +0.014 | +0.040 | -0.19 | -0.08 |
| so3hi+exp+blur | -0.002 | +0.003 | -0.36 | -0.49 |

**Blur model minus main method.** Source: `report_v2_localw/report.md`, "Motion-blur model". `analyze.py` computes this table with local and tto, whatever the main score.

<!-- check:blurmodel -->
| kind | level | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean |  | -0.46 | +0.000 | -0.38 |
| blur | L5 | -0.28 | -0.015 | +0.08 |
| blur | L6 | -0.03 | -0.037 | +0.62 |

**Sharpest third of the held-out images only**, difference to fixed. Source: `report_v2_localw/report.md`, "Blur, sharpest third". They are fixed before any result, from WP2's split and the ground-truth poses: in each scene, the third of the held-out views with the lowest camera speed (12 of 36 in fr1, 10 of 31 in fr3; `analyze.py` slow_views). A slow camera is used as a proxy for little real motion blur; the blur in the images is not measured. Every method is scored on the same views. The table uses local and tto.

<!-- check:sharp -->
| level | method | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean | exp | +0.37 | -0.010 | +0.42 |
| clean | so3 | +1.10 | -0.041 | +2.03 |
| clean | so3hi | +0.70 | -0.028 | +1.85 |
| clean | so3hi+exp | +1.28 | -0.039 | +2.35 |
| clean | so3hi+exp+blur | +0.94 | -0.041 | +2.07 |
| blur L5 | so3hi+exp | +1.17 | -0.035 | +2.01 |
| blur L5 | so3hi+exp+blur | +1.07 | -0.052 | +2.24 |
| blur L6 | so3hi+exp | +1.03 | -0.031 | +1.60 |
| blur L6 | so3hi+exp+blur | +1.21 | -0.067 | +2.27 |

**What this shows.**
- **Main method at blur L6:** its PSNR is no lower than its clean. Its LPIPS is worse by +0.040, and by +0.014 at L5.
- **The blur model removes most of that LPIPS loss:** −0.037 at L6 and −0.015 at L5. On clean the difference rounds to +0.000.
- **The cost in PSNR:** localw −0.27 dB at L5, −0.03 dB at L6 and −0.44 dB on clean (§2.1 pairs). These are means over the two scenes; at L6 the sign differs by scene (fr1 +0.06 dB, fr3 −0.11 dB). The winner rule judges PSNR, so blur L5 goes to the main method and blur L6 is a tie.
- **On the sharpest third, at blur L6,** the blur model has the lower mean LPIPS (−0.067 against −0.031 vs fixed) and the higher mean PSNR (+1.21 against +1.03). Per scene, its LPIPS is lower in both, but its PSNR is higher only in fr1 (fr3: −0.11 dB against the main method). At L5 its PSNR on these views is 0.11 dB below the main method's.

<!-- fig:fig_blur -->
![Blur: LPIPS and PSNR on all views and on the sharpest third](figures/fig_blur.png)

**Figure `fig_blur`.** fixed, so3hi+exp and so3hi+exp+blur on clean, blur L5 and blur L6. (a) LPIPS (local) on all held-out views: each (scene, seed), and the mean over seeds, then scenes (line). (b) localw PSNR gain over fixed on all views: bar = mean, dots = (scene, seed). (c), (d) The sharpest third of the held-out views (lowest camera speed, §6): local LPIPS and local PSNR minus fixed, as the mean over those views, then seeds, then scenes (`report_v2_localw/report.md`, "Blur, sharpest third"). As means over seeds and scenes, the blur model stays within 0.003 of its clean LPIPS at L5 and L6 and has the lower LPIPS on the sharpest third at both levels. Its mean localw gain over fixed is below the main method's on clean, L5 and L6; at L6 it is above it in fr1, in both seeds.
<!-- /fig -->

No LPIPS threshold for judging blur has been agreed. `analyze.py` has the option `--blur-lpips`, but it was not used, so no LPIPS-based winner is reported.

## 7. Pose learning rate (so3hi − so3)

Source: `report_v2_localw/report.md`, "Pose learning rate". The column that `analyze.py` labels "local PSNR" in this table is computed with the report's main score (`analyze.py`:346 uses `st`). In the localw report it is therefore localw. All 104 trainings of so3hi, so3hi+exp and so3hi+exp+blur ran with `--optimizers.camera-opt.optimizer.lr 0.001` (`run_meta.json`, `argv`); the 2 stage-A so3 retrains have no such option (Nerfstudio's default 1e-4).

<!-- check:poselr -->
| kind | level | PSNR, main score localw (labelled "local PSNR" in report.md) | 95% | ATE so3 -> so3hi (cm) |
|---|---|---|---|---|
| clean |  | -0.18 | [-0.65, 0.02] | 0.74 -> 1.41 |
| pose_rot | L3 | +0.10 | [0.02, 0.25] | 0.74 -> 1.44 |
| pose_rot | L4 | -0.07 | [-0.27, 0.05] | 0.99 -> 1.60 |
| pose_rot | L5 | +4.40 | [3.96, 4.84] | 3.91 -> 5.11 |
| pose_trans | L3 | +0.01 | [-0.03, 0.05] | 0.74 -> 1.38 |
| pose_trans | L4 | +0.11 | [-0.03, 0.35] | 0.81 -> 1.49 |
| pose_trans | L5 | +2.74 | [2.12, 3.37] | 5.67 -> 3.22 |

As row means, so3hi (1e-3) is well above so3 (1e-4) only at the largest level of the window: so3hi − so3 is +4.40 dB at pose_rot L5 and +2.74 dB at pose_trans L5. At L3–L4 and on clean the two are within 0.2 dB. The so3hi trajectory has a higher ATE than the so3 trajectory (learning rate 1e-3 against 1e-4) in every cell except pose_trans L5. The so3 runs are WP2 checkpoints trained on va, while the so3hi runs were trained on tool, so these differences are not attributed to the learning rate alone (§10).

## 8. Cost

The cost of each training was measured on tool (RTX 4060 Ti 16 GB; the WP4 queue ran one job at a time, see §10).
- **Sources:** `run_meta.json` gives `train_wall_s` and `cost.peak_gpu_mem_{allocated,reserved}_mb`; `eval/val_record.json` gives `wall_s` (evaluation, including tto) and `n_gaussians`.
- **Statistics:** mean over all trainings of each method, with the maximum for peak memory. The methods were trained on different planned cells (`实验计划.md` §2), so the means are not cell-matched.
- **fixed and so3:** the only trainings are the 2 stage-A control runs each. Their other runs are WP2 checkpoints, re-scored.
- **Parameters per frame:** from the method flags, which say how many values each training frame gets:
  - pose `SO3xR3`: 6 values;
  - linear exposure: 1 log gain (`model.py`:104);
  - per-frame blur model: 6 motion values (`model.py`:126), plus 1 global exposure time (`model.py`:124).

  The totals are for the clean training sets: 215 frames for fr1, 186 for fr3.

<!-- check:cost -->
| method | trainings | train s mean (min–max) | eval s mean | train + eval min | peak allocated MB | peak reserved MB | Gaussians mean (k) | parameters per frame | extra parameters, clean fr1 / fr3 |
|---|---|---|---|---|---|---|---|---|---|
| fixed | 2 | 534 (534–535) | 84 | 10.3 | 950 | 1278 | 238 | 0 | 0 / 0 |
| exp | 12 | 540 (521–553) | 86 | 10.4 | 949 | 1280 | 229 | 1 | 215 / 186 |
| so3 | 2 | 573 (570–576) | 84 | 11.0 | 960 | 1292 | 228 | 6 | 1290 / 1116 |
| so3hi | 28 | 540 (510–567) | 81 | 10.4 | 1148 | 1498 | 196 | 6 | 1290 / 1116 |
| so3hi+exp | 64 | 548 (522–586) | 82 | 10.5 | 1130 | 1482 | 189 | 7 | 1505 / 1302 |
| so3hi+exp+blur | 12 | 1053 (1021–1088) | 82 | 18.9 | 1183 | 1704 | 196 | 13 + 1 global | 2796 / 2419 |

**The blur model is the expensive part.** Its training takes 1.92× as long as the main method's (1053 s against 548 s). The plan assumed 1.5×. This ratio compares all 12 blur-model trainings with all 64 trainings of the main method, which cover more cells; on the same 12 cells and seeds the main method takes 541 s, and the ratio is 1.95×. Its peak reserved memory is up to 1704 MB.

**The main method costs about as much as fixed.** It takes 10.5 min per run against 10.3 min, and has 7 extra parameters per frame. Its mean number of Gaussians is lower: 189k over all its trainings, against 238k for fixed, whose only trainings are the clean stage-A runs.

A re-score of a WP2 run takes 83 s on average (72–112 s, 120 re-scores).

<!-- fig:fig_cost -->
![Cost per method](figures/fig_cost.png)

**Figure `fig_cost`.** Cost per training on tool, from the run files of the 120 trainings; n per method is in the labels (fixed and so3 have only the 2 stage-A clean runs). Left: training time, mean, with min–max. On the blur model, the dashed line is the plan's assumption (1.5× the main method); the bar is the measured 1.92×, all blur-model runs against all main-method runs; on the same cells and seeds it is 1.95× (§8). The methods were trained on different planned cells, so the bars are not cell-matched. Middle: peak GPU memory, the maximum over the runs (solid reserved, light allocated). Right: mean number of Gaussians. The blur model (hatched) is drawn apart from the other methods.
<!-- /fig -->

## 9. Expected versus observed (`实验计划.md` §6)

The expected numbers come from the plan, which took them from a local machine (RTX 5070 Ti, different environment). Where a result differs, the explanation used is only the one in the plan's "如果不一样" column; no new cause is given.

| degradation | expected (§6) | observed (localw, v2) | verdict |
|---|---|---|---|
| pose_rot | main method within 0.2 dB of its clean at L3 and L4; L5 drops 1.5–3.5 dB; critical point between L4 and L5, nearer L5 | L3 0.00, L4 0.06, L5 2.66 dB; critical point L4–L5 | **matches**. Where inside L4–L5 the point lies cannot be read from the window |
| pose_trans | L3–L5 within 0.5 dB of clean (local reference L5 −0.36); critical point past L5 | L3 0.02, L4 0.11, L5 0.58 dB; critical point > L5 | **partly**. The critical point is past L5 as expected, but L5 is 0.08 dB over the 0.5 dB band. The "if different" case (L5 drops a lot: convergence range smaller than locally) does not apply, since L5 stays far below 1 dB |
| drift | localw hardly drops (fixed neither); aligned and ATE get worse with the level; the main method cannot fix ATE | localw loss ≤ 0.08 dB for the main method and ≤ 0.39 dB for fixed. Aligned loss of fixed 0.63 → 4.28 (scale) and 0.32 → 2.51 dB (yaw). ATE of fixed 0.43 → 1.89 and 0.38 → 1.59 cm. The main method's ATE is above fixed's in all four cells | **matches** |
| exposure | main method L4, L5 ≈ clean (local reference L5 −0.11); exp also near its own clean but about 0.9 dB below the main method | main method L4 0.02, L5 0.21 dB; exp L4 0.07, L5 0.16 dB; main − exp +0.86 (L4), +0.76 (L5), +0.80 dB (clean) | **matches** |
| blur | L6: main method PSNR unchanged, LPIPS worse by about 0.05; the blur model recovers most of it; small gain at L5 | L6: localw loss −0.08 dB (no drop), LPIPS (local) +0.040; blur model −0.037 at L6, −0.015 at L5, +0.000 on clean | **matches**. The LPIPS gain appears on the blurred levels and not on clean, so the plan's "if different" case (the same gain on L5, L6 and clean) does not apply. The blur model also lowers localw PSNR (§6), which §6 of the plan does not address |
| noise, stride | main method not worse than fixed (local reference noise L5 +1.3, stride L4 +1.4 dB) | noise L5 +1.41, stride L2 +0.67 dB (one seed, k0) | **matches** (one seed) |
| clean | main method localw about 1 dB above fixed; aligned about 4 dB lower (protocol) | localw +1.09 dB; aligned −3.78 dB | **matches** |

## 10. Limitations

- **Window.** Only 1–3 levels per kind were run, so a critical point is an interval of tested levels. Behaviour outside the window (for example pose L6 or exposure L6) is not known from this round (`实验计划.md` §9).
- **Two seeds.** The win rule needs the same sign in every seed. With only k0 and k1, the 5 tie cells, and the decisions on the 22 pairs below 0.3 dB (§2.1: 7 inside a tie set, 8 decided by the rule, 7 not compared), rest on two seeds. Stage E (k2) was not run (user, 2026-12-13). noise L5 and stride L2 have one seed.
- **Two hosts.** The baselines fixed and so3 are WP2 checkpoints: 113 of the 120 were trained on va, the other 7 on tool. All of them were re-scored on tool. The WP4 methods were trained on tool.
  - The stage-A/B0 controls passed 8/8 (`refine-logs/orchestration/s03_report.md`). The re-scores match WP2 per view to ≤ 3.8e-06 dB.
  - But the same seed trained on the two hosts differs by about 0.1–0.15 dB: fr3 fixed clean k0 scores 23.514 (aligned) when retrained on tool in stage A, against 23.36 for WP2's own k0 checkpoint re-scored on tool (+0.15 dB; WP2's 5-seed mean is 23.379).
  - This is of the same size as `SIDE` (0.1 dB) and close to `MIN_ADV` (0.2 dB). Differences between a WP4 method and fixed or so3 that are below about 0.3 dB (the clean, pose and drift pairs in §2.1) can therefore partly come from the host. Gains of 1 dB or more are much larger than the host difference these controls show; the controls do not measure the host effect on them directly.
- **One host, one GPU.** All trainings ran one after another on one RTX 4060 Ti on tool, so the times in §8 are specific to this host; the WP4 queue ran one job at a time under its own GPU lock, and no other GPU work was scheduled on tool while it ran (`实验计划.md` §9); the lock itself does not block programs outside WP4.
- **Validation only.** The test views were not opened (`sealed/` untouched). Test is scored once, after the methods and rules are final.
- **Plan numbers from another machine.** The expected values in §9 come from a local machine with a different environment, and are only a reference.
- **The pause.** The user paused the queue from 17:16 to 19:03 on 2026-12-12. It has no effect on the results. The interrupted run started over from scratch and ended ok, and no run was counted twice (`s04_report.md`).
- **Label in the pose-learning-rate table.** That table in `report.md` labels its PSNR column "local", but it uses the main score (§7). Only the label is affected.

## 11. Files

Every path is under tool `/home/ryan/ws/vamr/wp4/`. The mirror is in `wp4-correction/remote-mirror/`.
- `outputs/report_v2_localw/{report.md,cells.csv,winners.csv}`: the main report.
- `outputs/report_v2/`: local, the secondary score.
- `outputs/report_v1_localw/`: k0 only.
- `outputs/<scene>/runs/<run>/{run_meta.json,cost.json,eval/val_metrics.json,eval/val_record.json}`: the 120 trainings.
- `outputs/wp2_rescore/<scene>/<run>/eval/`: the 120 re-scores.
- `outputs/formal_log.tsv`: one row per run.
- `wp4-correction/scripts/s06_tables.py`: the derived tables of §3–§8. Output: `refine-logs/orchestration/s06_tables.{json,md}`.
- `docs/figures/`: the figures of this document (also in `wp4-correction/figures/`); `figures/data/figure_numbers.json` holds every plotted number. Made by `wp4-correction/scripts/make_figures.py`, checked by `wp4-correction/scripts/figure_asserts.py` (`refine-logs/FIGURE_ASSERTS.json`, negatives in `FIGURE_ASSERTS_negative.json`).
- `wp4-correction/scripts/results_check.py`: the number check of this document and its Chinese version (`refine-logs/RESULTS_CHECK.json`, negatives in `RESULTS_CHECK_negative.json`).
