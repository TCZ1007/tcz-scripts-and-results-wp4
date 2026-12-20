# Discussion: limitations, revisions and what the results do not say

What a reader must know before using the numbers of [results.md](results.md). Index of all documents:
[../README.md](../README.md). This is an analysis study of a fixed 3DGS baseline (Nerfstudio 1.1.5 `splatfacto` with
its defaults), not a new method: it measures, under a plan frozen before any data existed, how far the training inputs
can be degraded; it does not tune anything and does not explain mechanisms.

## 1. What criterion (a) measures (O15)

During the campaign, criterion (a) judged fr1 `pose_rot` and `pose_trans` degraded in some repeats already at the
smallest level, while the mean validation SSIM equalled the clean references. Diagnosis (decision O15): not a bug. The
5 clean references differ only by seeds, so the per-view band of (a) is narrow (fr1 `fixed` m_range 0.0016 in SSIM);
any change of the training poses, even far below the error of TUM's ground truth, re-orders the per-view SSIM and puts
some views below the band. The user decided not to change the criterion. Consequences, as reported:

- For the pose kinds, the (a) onset is "the onset of a detectable change of the reconstruction", not a loss of image
  quality; the quality loss is read from (b), the PSNR −1 dB point.
- The effect is not limited to the pose kinds: at the smallest level, single degraded repeats with an unchanged mean
  also occur for fr1 `blur` (validation) and for several other kinds on test, always with |ΔPSNR| < 0.1 dB
  ([results.md §5](results.md#5-criterion-a-for-the-pose-kinds-decisions-o15)).
- **Limitation:** the densify round placed its extra levels by (a) only. For the pose kinds, whose (a) onset lies at
  or near the smallest levels, the (b) point is interpolated between coarse levels about a factor of 4 apart (e.g. fr1
  `pose_rot` 0.439° → 1.8°), not measured on a densified grid.
- Changing (a) after seeing the data would have been a post-hoc revision; it was not done.

## 2. Limitations of the data and the degradations

- **Resolution.** Coarse levels grow by a constant factor per kind (r ≈ 1.9–4.4, [data.md §7](data.md#7-levels-frozen-in-levelsjson--levelslockjson-before-any-training)); one densify round can at best halve an onset
  interval on a log scale and a mixed midpoint does not shrink it. Onset and collapse hold only for these levels and
  repeats. With 2–4 repeats there are counts and min–max only: no confidence intervals, no significance; "mixed" means
  not reproducible with n repeats.
- **Deterministic kinds.** `drift_scale`, `drift_yaw` and `blur` have identical inputs in every repeat (repeats differ
  only by the training seed); a `stride` repeat is a different frame offset.
- **No ranking of kinds.** The eight kinds have different units; their levels are not comparable, so no kind is
  called "more sensitive" than another.
- **Depth** is agreement with the Kinect sensor depth, not ground-truth geometry; the supported-pixel set changes with
  the condition (coverage is part of (c)).
- **fr1** images already contain motion blur and auto exposure: its "clean" references are not perfectly clean, which
  matters for `blur` and `exposure`. fr1 was undistorted with the published calibration, and the depth images with the
  same map under the assumption that they are registered to the raw colour grid; TUM's own page recommends not
  undistorting the pre-registered depth. The fr1 clean depth checks passed (depth ratio within [0.95, 1.05]).
- **Frame rates.** fr3 results hold for WP1's 1/10 frame subsampling (186 training frames), fr1 results for 1/2 (215).
- **Drift kinds.** The aligned evaluation removes only the best rigid part; separating "map broken" from "map
  displaced" was recorded in the plan but not run.
- **Blur model.** Forward warp of the clean image along the motion-capture trajectory with clean depth; occlusion and
  depth changes during the exposure are ignored.
- **Metrics.** splatfacto's own PSNR/SSIM/LPIPS(AlexNet); WP1 and pilot numbers (official 3DGS metrics, LPIPS-VGG) are
  references only.

## 3. The `so3` arm and the joint cells

- **`so3` clean references are lower than `fixed` ones** (validation PSNR fr1 19.217 vs 22.375 dB, fr3 21.891 vs
  23.379 dB, aligned score; [results.md §3](results.md#3-calibration-validation-primary-score)). Every `so3` difference
  is taken against the `so3` clean references: a `so3` row with ΔPSNR near 0 means "as good as the `so3` clean
  references", not "as good as `fixed` clean".
- `so3` results are paired differences of switching pose optimisation on for these inputs (same condition, seeds and
  host). They are not described as a correction and not attributed to a mechanism. At the smallest pose levels the
  optimised training poses end up farther from ground truth than the input poses ([results.md §6](results.md#6-pose-optimisation-so3-versus-fixed-poses)).
- `so3` was run on coarse levels with k = 0, 1 only (no densify pairs) and only for the pose kinds. The `fixed`
  columns of the Section 6 tables of results.md are level results (at densified levels they include k = 2, 3), not
  only the paired runs (S13-2).
- **fr1 joint cells cover only weak pose errors.** The joint axes are the last stable / first degraded coarse levels of
  (a); for the pose kinds these are the two smallest levels (fr1 `pose_rot` 0.0263° / 0.107°, `pose_trans` 0.0221 cm /
  0.0947 cm), where the mean SSIM barely changes. "No interaction detected" in all 12 cells holds for these cells only;
  the runbook's halving/refinement follow-up was not run.

## 4. Execution facts and revisions

None of the items below changed a criterion, threshold, level, seed, training setting or the run set of the plan.

| Item | What happened | Effect on the results |
|---|---|---|
| V1 / O5 | Plan revision before any GPU run: dynamic pull queue, tool tail rule, campaign advancing by frozen rules | scheduling only |
| O7, S05-1b, S05-2 | tool's start gate re-checked per stage; then tool removed (record push at ≈ 20 KB/s) | va ran alone for a while |
| O8, S05-4, S05-7, O12 | tool brought back with small pushes; one transient ssh error first removed it again, then pushes were retried | cross-host checks ran later (both PASS) |
| O9, S05-5 | record-completeness flake → attempt excluded, same-seed retry; rule: one automatic retry for such flakes | 1 attempt excluded |
| O10, S05-6 | code copy during an active run → attempt excluded; copies only while drained, enforced | 1 attempt excluded |
| O11, O14, S05-9 | va slowness diagnosed (shared host); thread limit 8 and node-local nerfstudio output on va | cost per host, wall-time caveat ([environment.md §4](environment.md#4-thread-setting-and-output-location-on-va-decision-o14)) |
| O13, S05-8 | tool participation made stable (async pushes; same-seed va duplicate if a tool push blocks a va-needed feed) | scheduling only |
| O15 | (a) sensitive for pose kinds, recorded, not changed | wording of (a) for pose kinds; densify-by-(a) limitation (Section 1) |
| O16 | tool's NVIDIA user-space libraries upgraded by unattended-upgrade at 06:49:39–06:51:01 CET on 2026-12-04 | 2 attempts excluded, run repeated on va; tool unused afterwards ([environment.md §5](environment.md#5-tool-driver-event-decision-o16)) |
| S11-1, O17 | count 406, not the 405 of the campaign report (duplicate-claim "skip" overwrote one entry) | count corrected ([training.md §4](training.md#4-the-campaign)) |
| S11-3 | 1516 tool-only files (renders, `poses.npz`, training logs of tool runs) not on va; not used by scoring | figures read them from tool directly (S12-1) |
| S11-4 | exact ties q = q_min; one cell classed degraded by one unit in the last place | no level verdict changes |
| s13 audit (A7, S13-1…S13-5) | 22 audit items, final 21 PASS / 1 WARN: A7 (the O16 requeue of an infrastructure failure was not a rule frozen in advance; a disclosed deviation that cannot be frozen afterwards); other findings fixed by wording, captions, one figure outline and extra checks | no number, run, verdict or protocol changed |

### Differences from the team runbook (summary)

The plan lists 29 differences (R1–R29, plan §12); the main ones:

| Runbook | Here | Why |
|---|---|---|
| fr3 stride 4, val 0 / test 4 | WP1's 249 frames (1/10), test 0 / val 4 | keep WP1's test set |
| adaptive doubling, up to 5 repeats | fixed coarse grid (6 levels × 2 repeats) + one densify round (≤ 4 repeats), vote table | budget (user decision D6) |
| doubling (2×) level spacing | 6 levels geometric from the resolvable start to the configured ceiling (r ≈ 1.9–4.4) | cover onset and collapse with 6 levels (O1) |
| pose optimisation on fr1 incl. refined levels | both scenes, coarse levels only, 2 repeats, same host and condition | D7 |
| joint 2×2 + halving/refinement | 2×2 × k = 0, 1 only, axes from the coarse grid | D7 |
| one RTX 4070, Windows | three slots on two Linux hosts, cross-host check | D5, F5 |
| retry with an alternative seed | retry with the same seed (keeps the pairing) | S02-18 |
| init 1 cm, ≤ 200k points | WP1's parameters (2 cm, ≤ 300k, 0.1–5 m) | D2 |
| — | fr1 undistortion, depth retention also requires coverage, extra exploratory test column | S02-6, S02-2 |

## 5. Relation to the pilot (WP2 pose jitter)

The pilot (`wp2-pose-jitter`) measured rotation and translation jitter on fr3 with fixed poses, 217 training frames,
a different split and the official 3DGS metrics; its PSNR −1 dB tolerance was 0.25° for rotation and 0.5 cm for
translation. WP2 v2 uses the same tolerance definition as its criterion (b): on fr3 validation (`fixed`, aligned)
ℓ_tol is 0.241° for `pose_rot` and 0.683 cm for `pose_trans`, with crossings at 0.291° and 0.746 cm. Because split,
training frames, metric implementation and levels differ, the two are references for each other, not a replication
test.

## 6. What the results do not say

- No ranking of the eight kinds; no statement that pose optimisation "fixes" or "corrects" anything.
- No claim beyond the tested levels, repeats, scenes and frame rates; no confidence intervals or significance.
- No interaction claim outside the 12 fr1 cells.
- Cost numbers are per host and not performance measures.
