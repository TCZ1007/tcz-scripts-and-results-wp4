# Discussion: limitations, revisions and what the results do not say

What the measurements of [results.md](results.md) can and cannot carry. Index of all documents:
[../README.md](../README.md). This is an analysis study of a fixed 3DGS baseline: it describes whether an effect seen
in WP2 v2 on TUM appears on two Replica scenes; it proposes no method and ranks nothing. All times are CET.

## 1. What the criteria measure

- **(a)** compares each held-out view with the narrow SSIM band of 5 clean references that differ only by seeds. For the
  pose kinds its onset is the onset of a **detectable change** of the reconstruction (WP2 v2 decision O15, kept
  unchanged), not a loss of image quality; that loss is read from **(b)** (the PSNR −1 dB crossing), ΔSSIM and ΔPSNR.
- **(b)** is a practical tolerance (1 dB) on the mean over the validation views, interpolated on the measured strength.
- **(c)** compares rendered depth with the Replica depth, which is the rendered depth of the mesh, not a sensor: on
  Replica (c) measures agreement with the rendered geometry.
- All three are relative to the clean references of the same arm: `so3` numbers are relative to the `so3` clean
  references, which are themselves lower than the `fixed` ones (results T5).

## 2. Limitations

- **Two repeats per level** (k = 0, 1), **one sampling** of each condition, **no densify round** in the coarse
  protocol: onset intervals have the resolution of the grid, and a 1–1 split stays mixed. No confidence intervals are
  given. The fine round keeps two repeats and one sampling; it adds levels, not repeats.
- **Grid resolution.** The levels are fr3's, so Replica and fr3 meet at the same absolute strengths, but most Replica
  `fixed` (a) onsets are "≤ smallest level" on that coarse grid. A finer grid from Replica's own probe start (plan §15)
  was recorded but not run. After seeing the coarse validation and test results, the user chose instead a fine round on
  smaller levels derived from fr3's grid by a fixed rule (plan revision V2, decision O16; [results.md §11](results.md#11-fine-round-plan-revision-v2)):
  on the merged validation grid every `fixed` (a) cell has an onset interval. Its onsets still hold only for the tested
  levels, with two repeats and one sampling.
- **Fine-round test secondary.** The test split had been opened before the fine-round levels were chosen; the fine-round
  test columns are secondary, validation is primary.
- **Nominal 30 Hz time base.** Replica has no time stamps; `blur` levels in seconds assume one frame per 1/30 s (plan
  §4.3, decision O6). The blur displacement in px is given as a derived auxiliary axis in the figures.
- **JPEG clean images.** The Replica "clean" images are JPEG renderings; the clean references contain the compression
  artefacts ([data.md §3](data.md#3-tum-format-adapter-scriptss03_10_prepare_replicapy)).
- **Rendered depth.** Depth is ground truth of the rendered mesh; pixels beyond 5 m exist in room0 and are excluded only
  from the initial point cloud.
- **room0 `so3` unaligned (a).** One clean reference has leave-one-out retention 0, so the unaligned (a) of that cell
  cannot mark a run as degraded (decision S06-2); the primary aligned score is not affected.
- **Two scenes, every 10th frame.** Results hold for `room0` and `office0` with 150 training frames
  each, at 1200×680.

## 3. Revisions and decisions that a reader should know

| Decision | What happened | Effect on results |
|---|---|---|
| O8, O9 → plan revision V1 (O13) | The data route changed before any condition or training existed: tool's verified copy of the archive, relayed sources, va re-prepared ([data.md §2](data.md#2-archive-and-integrity-chain-plan-revision-v1-accepted-by-the-user)). Recorded as a revision only after the audit; **accepted by the user on 2026-12-07 (decision O15)** | none: same archive bytes (hash chain), same levels, runs, thresholds |
| O16 → plan revision V2 | A fine round on small levels by a fixed rule, `fixed` arm only, 62 runs, decided on 2026-12-07 after the coarse validation and test results had been seen; scored on the merged grid with the coarse calibration and q_low; own freeze, lock and test opening ([evaluation.md §8](evaluation.md#8-the-fine-round-merged-grid-and-its-own-lock-chain-plan-revision-v2)) | adds results.md §11; the coarse sections unchanged; fine-round test secondary |
| O11, S04-3 | Env lock files missing in this workspace; two smoke attempts refused before training and excluded; lock files written (= WP2 v2's) | none |
| S05-1 | Code-deployment record missing at the first campaign start (stopped before any claim); record written after verification | none |
| S03-7 | A fix to a tool-only helper was deployed after the va data pipeline; not re-run | none on the data used |
| S06-2 | room0 `so3` unaligned q_min = 0.000 (Section 2) | unaligned (a) of one cell uninformative |
| S06-1 | The frozen validation `scores_val.json` has `val_frozen_sha256` null (written before the freeze) | none |
| O14 | Two check-script audit items (A11, A12) awaited their re-review after the reviewer's usage limit; in s15b A12 passed, A11 is FAIL after its third re-review (later fixes pass the checks, not reviewed; the user decides), and six s15b re-reviews still wait for the usage limit | none (checks pass) |

## 4. Relation to WP2 v2

The v2 numbers in the comparison tables are read from WP2 v2's report tables after its own audit (files and sha256 under
each table of [results.md §7](results.md#7-replica-vs-tum-plan-12)). Replica uses fr3's levels; fr1 appears on its own
levels. Replica and TUM differ at the same time in synthetic rendering vs real capture, scene content, trajectory,
resolution (1200×680 vs 640×480), training frames (150 vs 186 / 215), JPEG vs PNG
source images, rendered vs sensor depth and the nominal vs real time base. A difference between a Replica and a TUM
column is therefore described, never attributed to one of these.

## 5. What the results do not say

- Not that 3DGS is generally more or less tolerant on synthetic data: two scenes, one baseline.
- Not which TUM property produced a v2 effect: several differ at once (Section 4).
- No ranking of kinds: the levels of different kinds are in different units.
- Nothing beyond the tested levels: onsets and collapses hold for the tested levels and repeats only.
- Nothing about methods: `so3` is a matched arm of the same baseline, its differences are paired differences of
  switching pose optimisation on for the same inputs.
