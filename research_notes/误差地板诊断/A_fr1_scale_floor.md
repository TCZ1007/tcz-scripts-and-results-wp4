# A — Where the fr1 "image + depth ≠ mocap" floor comes from (TUM fr1/desk; post-hoc diagnostic)

Written 2026-12-21. **Diagnostic only:** it reads the reference (`score/heldout.npz` G_train and TUM `groundtruth.txt`), so nothing here may be used to tune a method that is later judged with the frozen protocol. CPU only; no project data, package, code or git state was changed. All re-estimations use RANSAC seed k3. Raw fr1 frames come from `~/dl/fr1_desk.tgz` in WSL (sha256 `e983d683…` = WP2's frozen `FR1_TGZ` value), extracted into the scratchpad; nothing else was downloaded except the TUM file-formats page and the Sturm et al. 2012 PDF from cvg.cit.tum.de. Scripts and raw outputs: `F:\Temp\claude\s\844278073277\scratchpad\floor_diag\` (scratch, may be cleared; file list in §6).

Labels: **[M]** measured in this diagnostic, **[PROJ]** read from project files, **[DOC]** TUM file-formats page or Sturm et al. 2012, **[INF]** my inference.

Reproduction check [M]: re-estimating the project's edges from the match caches reproduces `outputs/loops/gap_*_k3.npz` and `loops_*_k3.npz` (max |ΔZ| 2.3·10⁻¹⁵ Kabsch, 2.4·10⁻⁸ reproj_all, 3.7·10⁻⁸ loops) and s05's ratios (fr1 0.98605 / 0.98441, fr3 0.99605 / 0.99621). So every "prep" number below is the project's own pipeline.

---

## 0. Bottom line

1. **WP2's preprocessing is not the cause.** The depth really is registered to the raw colour pixel grid, so undistorting depth with the colour map (WP2) is geometrically right. Reading raw depth instead changes nothing (median length ratio 0.9845 vs 0.9844). [M]
2. **No published calibration closes the gap.** TUM's depth factor is already in the files. Applying it again overshoots (ratio 1.019–1.022); removing it undershoots (0.951–0.954). TUM's recommended ROS-default intrinsics move fr1 to 0.983–0.997, depending on the edge set. That comes from error cancellation (uncorrected lens distortion), and edges and most trajectories get worse on both scenes. [M]
3. **The fr1 deficit is real and static.** A robust scale fit gives 0.9836 ± 0.0004 for fr1 and 1.0036 for fr3. It does not depend on camera speed and survives removing a hand-eye rotation and lever arm (0.987). Image rotation magnitudes are also 0.7 % short of mocap's on fr1. [M]
4. **Timing is real but explains only a small part.**
   - Colour–depth offset: depth content is 14.4 ms older than colour at zero timestamp difference. fr1's free-running streams add −19…+19 ms per frame (median effective offset ≈ −21 ms). fr3: −15 ms. [M]
   - Image–mocap offset: the colour images match the mocap ≈ 14 ms (fr1) / 10 ms (fr3) before their timestamps. [M]
   - Correcting both takes B1 on Clean (fr1) from 1.90 to 1.73 cm and its rotation RMS from 1.19° to 0.93°. It moves the Clean scale bias κ from −1.66 % to −1.35 %. [M]
5. **There is also a reference-side frame offset.** On fr1, image relative rotations equal the mocap ones conjugated by a fixed 2.0° rotation (fr3: 0.74°), plus a ≈ 1 cm lever arm. With ROS-default intrinsics (cy = 239.5 instead of TUM's 255.3) its x part drops from −1.86° to −0.20°. It accounts for ≈ 0.9° of the image-only trajectory's 2.1° rotation error. Trajectories anchored to the reference by priors do not carry it. [M]/[INF]
6. **Split of the fr1 floor** (B1 on Clean, 1.90 cm centre RMSE):
   - our preprocessing and published calibration: ≈ 0;
   - colour–depth timing: 0.12 cm GT-free, 0.15 cm with mocap motion;
   - image–mocap timing: ≤ 0.03 cm;
   - scale: ≈ 0.1 cm (SE(3) 1.87 → Sim(3) 1.75 cm);
   - **unexplained: ≈ 1.6 cm (≈ 85 %).**

   The Clean "image-only scale fit moves the trajectory 2.3 cm" result is different: it is entirely the scale deficit, of which ≈ 15–20 % is colour–depth timing and the rest needs a reference-derived constant. [M]/[INF]
7. **What a fix would require.** Changing WP2 preprocessing with published values would not help. The only real scale fix is a reference-derived fr1 depth constant (≈ ×1.014), declared as a dataset calibration, as ORB-SLAM2 did for fr2. The one GT-free improvement is method-side: look depth up at the colour time. Details in §4. [INF]

---

## 1. How WP2 prepares fr1 and fr3 (Q1)

### Facts [PROJ] / [M]
- **Code:** `WP2/vamr_scripts/wp2v2_for_wp4/scripts/s03_10_prepare_scene.py`, with `tum_lib.py` and `v2_common.py`; records in `data/fr1_desk/undist.json` and `split.json`.
- **Association:** rgb → depth, then rgb-with-depth → groundtruth. Both use |Δt| < 0.02 s, greedy one-to-one by |Δt|, sorted by RGB time. The code calls this "equivalent to the TUM tool associate.py with offset 0".
  - fr1: 613 rgb, 595 depth, 2,335 gt rows → 573 associated (40 rgb have no depth).
  - Every 2nd associated frame is kept → 287 frames; split by i % 8 into 215 train / 36 val / 36 test.
- **Poses:** "associated groundtruth row, no interpolation", OpenCV c2w.
  - The gt row is +1.4 ms from the rgb time (median), range −4.7…+4.2 ms. [M]
  - Interpolating instead would move the reference by only 1.06 mm / 0.08° RMS on fr1 and 0.78 mm / 0.05° on fr3. [M]
- **Timestamps (selected frames)** [M]:
  - fr1 depth − rgb: median −7.6 ms, range −19.3…+19.0 ms. The two streams are free-running (median periods 32.08 vs 32.33 ms), so the pairing offset drifts.
  - fr3: +0.03 ms median, max 5.4 ms (synchronised).
- **fr1 undistortion:** RGB **and** depth.
  - TUM fr1 RGB calibration K = 517.3 / 516.5 / 318.6 / 255.3; D = (0.2624, −0.9531, −0.0054, 0.0026, 1.1633), read as OpenCV (k1, k2, p1, p2, k3).
  - `getOptimalNewCameraMatrix(alpha=0)` → K′ = 546.755 / 543.087 / 320.084 / 251.855, crop 639 × 479.
  - RGB uses `INTER_LINEAR`, depth `INTER_NEAREST`, border 0.
  - Depth values are untouched (5000 = 1 m). `undist.json` records the assumption: "TUM fr1 depth is registered to the raw colour pixel grid, so the same map is applied".
- **Verified against the raw archive** [M]:
  - 24/24 sampled prepared depth PNGs are bit-identical to `remap(raw, INTER_NEAREST)` + crop.
  - Prepared RGB is within 4 DN of `remap(raw, INTER_LINEAR)` (OpenCV 4.10 here vs 5.1 on the original host).
  - My distortion formula reproduces OpenCV's map to 3·10⁻⁵ px. The map moves pixels by a median of 8.0 px, max 10.1 px.
- **fr3:** byte copies of the TUM files, K = 535.4 / 539.2 / 320.1 / 247.6, 640 × 480. TUM says the fr3 images are already undistorted.

### What TUM documents [DOC]
- **File-formats page:**
  - "We recommend to use the ROS default parameter set (i.e., without undistortion), as undistortion of the pre-registered depth images is not trivial."
  - Its point-cloud snippet uses 525 / 525 / 319.5 / 239.5 with factor 5000, and the page notes the script "uses the default (uncalibrated) intrinsic parameters".
  - Depth: "We already pre-scaled the depth images of all sequences accordingly, so that no action on your side is necessary" (ds = 1.035 fr1, 1.031 fr2, 1.000 fr3).
- **Sturm et al. 2012:**
  - Registration: "The OpenNI-driver uses for this registration the factory calibration stored on the internal memory."
  - The depth factor was found by comparing Kinect depth with "the real depth as computed by the checkerboard detector from the calibrated RGB camera". It was "applied … already to the dataset". **ds is referenced to the RGB calibration, not to the mocap.**
  - Mocap timing: "approximately 20ms earlier than the color images. We corrected for this delay already in our dataset".
  - Depth timing: "the depth images arrive on average around 20ms later than the color images. However, we decided to keep the unmodified time stamps".
  - Rolling shutter: "the Kinect uses a rolling shutter for the color camera".
  - Reference accuracy: "the absolute error over the whole motion capture area is lower than 10mm and 0.5deg".

**Deviation:** WP2 deviates from TUM only on intrinsics and undistortion: it uses the calibrated model with undistortion instead of the ROS default. Depth scaling (none re-applied), association (associate.py defaults) and nearest-row poses all match TUM's tools.

### Does the deviation matter? Registration test (GT-free part) [M]
- **Method:** in every frame, find the 2D shift that best puts depth discontinuities (foreground side of jumps > max(10 cm, 8 %)) onto colour edges, on the **raw** grid. Remove the motion-induced part (§3) and take the median per 3 × 3 image region (fr1: 12–110 frames per region).
- **Result:** the static offsets lie within −0.6…+3.4 px (x) and −3.8…+1.8 px (y).
- **RMS misfit against each hypothesis:**

  | Hypothesis for the depth grid | RMS misfit |
  |---|---|
  | raw colour grid (WP2's assumption) | **2.4 px** |
  | undistorted pinhole grid with TUM-K | 6.0 px (predicts up to 6–8 px towards the corners) |
  | ROS-default pinhole grid | 16.6 px (predicts +13.5…+16.1 px vertical everywhere) |

- fr3 shows a similar small static offset (≈ −2 px in y, −1.8…+1.3 px in x).
- **Conclusion:** the depth is on the raw colour grid, as TUM says ("1:1"), so WP2's transform is right. The variants built on the other hypotheses (mixedA, mixedKB below) also have worse GT-free edge consistency.

---

## 2. Length ratio under camera / depth variants (Q2)

**How the variants are built:** same SIFT matches, same RANSAC streams, same refinement as `s00_diag` / `s03_loops`. Feature pixels of the prepared images are mapped back to raw pixels with WP2's own map.

**Columns:**
- "ratio" = s05's median |t_e| / |t_g| over edges with |t_g| > 5 cm (block-bootstrap 95 % CI in brackets).
- "scale" = Huber LS translation scale on gap + loop edges after removing a fitted hand-eye rotation (s2b).
- "s_r" = rotation-magnitude scale.
- "GT-free 3D" = median per-edge 3D residual of the final inliers (loops); a pure consistency measure, no reference involved.
- "κ / shift" = s05's image-only drift fit on Clean.

**fr1 (k3)**

| variant | ratio Kabsch gap | ratio reproj_all gap | ratio loops | scale | s_r | loop error vs ref | GT-free 3D | κ / shift | B1 centre | image-only SE(3) |
|---|---|---|---|---|---|---|---|---|---|---|
| **prep (current)** | 0.986 | 0.984 [0.977, 0.992] | 0.986 [0.978, 0.988] | 0.9836 | 0.993 | 1.63 cm / 0.99° | 6.75 mm | −1.66 % / 2.32 cm | 1.90 | 2.04 |
| prep, raw depth | 0.985 | 0.9845 | 0.986 | 0.9836 | 0.993 | 1.62 / 0.99 | 6.74 | −1.67 / 2.33 | 1.86 | 2.04 |
| **(d) ROS default, raw images** (TUM rec.) | 0.983 | 0.990 [0.973, 0.998] | 0.997 [0.979, 1.003] | 0.9918 | 1.0085 | 2.11 / 1.20 | 7.32 | −0.71 / 1.05 | 2.30 | 2.60 |
| TUM K, distortion ignored | 0.989 | 0.990 | 0.993 | 0.9897 | 1.005 | 2.03 / 1.23 | 7.42 | −0.98 / 1.38 | 1.92 | 2.04 |
| (b) colour rays B, depth on ROS grid | 1.008 | 0.981 | 0.991 | – | – | 2.47 / 1.68 | 8.36 | −1.17 / 1.72 | 2.21 | 2.91 |
| (b) colour rays B, depth on TUM-K pinhole grid | 0.987 | 0.991 | 0.989 | 0.9872 | 0.9935 | 1.63 / 0.96 | 7.21 | −1.34 / 1.88 | 1.77 | 1.80 |
| (c) prep, depth ÷ 1.035 | 0.954 | 0.951 | 0.952 | – | – | 2.51 / 0.99 | – | −4.98 / 6.93 | 2.82 | 4.42 |
| (c) prep, depth × 1.035 | 1.022 | 1.019 | 1.020 | – | – | 1.76 / 0.99 | – | +1.78 / 2.47 | 2.07 | 2.48 |
| (c) ROS, depth ÷ / × 1.035 | 0.951 / 1.017 | 0.957 / 1.025 | 0.963 / 1.032 | – | – | – | – | −4.06 / +2.77 % | 2.98 / 2.53 | – |
| depth at colour time, mocap motion | 0.991 | 0.985 | 0.989 | 0.9870 | 0.994 | 1.49 / 0.98 | 5.26 | −1.35 / 1.89 | 1.75 | 1.79 |
| depth at colour time, image-only motion (GT-free) | 0.992 | 0.986 | 0.9875 | 0.9862 | 0.993 | 1.50 / 0.99 | 5.44 | −1.41 / 1.98 | 1.78 | 1.87 |

**fr3 (k3)**

| variant | ratio Kabsch / reproj_all / loops | scale | s_r | loop error | GT-free 3D | κ / shift | B1 | image-only SE(3) |
|---|---|---|---|---|---|---|---|---|
| **prep (current)** | 0.996 / 0.996 [0.992, 0.9995] / 1.0045 [0.999, 1.007] | 1.0036 | 1.005 | 1.56 cm / 0.57° | 15.2 mm | +0.53 % / 1.54 cm | 1.39 | 3.01 |
| ROS default | 0.995 / 1.005 / 1.0075 | 1.0075 | 1.014 | 2.02 / 0.66 | 15.9 | +0.79 / 2.35 | 1.41 | 2.41 |
| depth ÷ / × 1.035 (fr3's own ds is 1.000) | 0.963 / 0.9625 / 0.9705 ; 1.031 / 1.031 / 1.040 | – | – | 2.75 ; 3.63 | – | −2.87 / 9.17 ; +4.04 / 12.35 | 3.21 ; 2.90 | – |
| depth at colour time, mocap motion | 0.998 / 0.996 / 1.004 | 1.0035 | 1.005 | 1.51 / 0.58 | 14.7 | +0.53 / 1.54 | 1.26 | 2.57 |

### Answer to Q2 [M] (interpretation [INF])
- **No variant built from published values brings fr1 to 1.000 while keeping the geometry consistent.**
  - The closest numbers come from the TUM-recommended ROS default (loops 0.997, scale 0.992).
  - Its rotations become 0.85 % too large (s_r 1.0085; tilt slope 1.045 after removing the hand-eye rotation).
  - Fitting a lever arm to it needs 5.5 cm, (0.8, −3.9, −3.8) cm, against (0.2, −0.7, 0.9) cm for prep.
  - Loop errors rise from 1.63 to 2.11 cm, the GT-free 3D residual from 6.75 to 7.32 mm, and B1 from 1.90 to 2.30 cm.
  - [INF] Its better ratio is the uncorrected pincushion distortion inflating lateral lengths, not a better model.
  - Its smaller κ (−0.71 %) is the same cancellation.
- **On fr3, the ROS default makes things slightly worse:** scale 1.0036 → 1.0075, loop error 1.56 → 2.02 cm, κ shift 1.54 → 2.35 cm. Only the image-only SE(3) error improves (3.01 → 2.41 cm).
- **TUM's depth factor:** a uniform depth factor scales the ratio exactly, as expected. fr1 would need × 1.015, which is neither "as is" (1.000) nor "apply TUM's factor again" (1.035).

### What kind of error the fr1 deficit is [M]
- **Not motion-induced.** Splitting the gap edges into tertiles:

  | by | speed tertile (median) | median ratio |
  |---|---|---|
  | reference angular speed | 15 / 24 / 42 °/s | 0.992 / 0.977 / 0.989 |
  | linear speed | 0.35 / 0.48 / 0.63 m/s | 0.976 / 0.986 / 0.989 |

  Rolling shutter or timing would grow with speed; the deficit does not.
- **Not the hand-eye calibration.**
  - Fitting t_e = s · dRᵀ(t_g + (R_g − I) dt) gives s = 0.9870 ± 0.0004 with dt = (0.22, −0.66, 0.86) cm ± 0.06; s = 0.9836 without dt.
  - With depth at the colour time: 0.9899 / 0.9870.
  - fr3: s = 1.0036 (gap edges only 0.9994).
- **Per-axis slopes after removing dR (fr1, gap + loops):** lateral 0.979 / 0.975, axial 0.992.
- **Focal scan (GT-based, diagnostic).** Scaling K′'s focal length by 0.98 / 0.99 / 1.01 / 1.02:
  - Rotation magnitudes match mocap only for a shorter focal: the median angle ratio reaches 1.000 near f × 0.99, and the Procrustes s_r is 0.9956 / 0.9985 at f × 0.99 / 0.98 (extrapolated 1.000 near f × 0.975). At f × 0.98 the length ratio rises to 0.991–0.995 (still not 1).
  - But the GT-free consistency does **not** prefer that focal. The pose-graph cost of edges + loops is 127.8 / 118.7 / **115.7** (TUM's f) / 116.8 / 119.6. 3D and reprojection residuals are flat (±1 %).
  - fr3: s_r = 1.005 at TUM's f; the cost is again lowest at TUM's f (42.8).
  - [INF] So the remaining ≈ 1.4 % cannot be attributed to the focal length from image evidence. A uniform depth scale is invisible to image consistency by construction. The split between depth scale, focal length, mocap and hand-eye is not identifiable here. ds being referenced to the RGB checkerboard rather than the mocap (§1) is how such a residual can survive TUM's correction.

---

## 3. Timing (Q3)

### Colour–depth [M]
- **Method:** the edge-alignment shift s* from §1 is regressed on the predicted image velocity F of the depth-edge pixels (from the reference motion): s* = b − F(a·Δt_ts + c).
- **fr1 (218 frames):** a = 0.89 ± 0.05, c = −14.4 ± 0.7 ms.
  - Forcing a = 0 fits much worse (weighted residual 9,091 vs 5,437 with a = 1), so the per-frame timestamp offsets are real.
  - Effective offset (depth minus colour): median ≈ −21 ms, range ≈ −32…+2 ms.
- **fr3 (247 frames):** c = −15.0 ± 1.1 ms (a not identifiable, Δt_ts ≤ 5.4 ms).
- This matches TUM's "depth … around 20 ms later" in sign and size.
- **Size:** at the median image speed of the depth-edge pixels (278 px/s fr1, 114 px/s fr3), colour and depth are misregistered by ≈ 6 px (fr1) and ≈ 1.7 px (fr3).
- **Confirmation:** I looked depth up at the colour time instead (per-feature, iterated twice).

  | effect | fr1 result |
  |---|---|
  | GT-free 3D residual (gap / loops) | 7.4 / 6.7 → 5.8 / 5.3 mm (mocap motion), 6.2 / 5.4 mm (image-only motion) |
  | pose-graph cost | 115.7 → 101.4 (image-only motion) |
  | Kabsch gap error | 1.64 → 1.15 cm |
  | loop error | 1.63 → 1.49 cm |

  With the sign of δ flipped (negative control), everything gets worse: 3D residual 9.3 / 7.8 mm, cost 210, B1 2.13 cm.

### Image–mocap [M]
- **Edges:** the project's own edges were compared with the reference interpolated at (t + τ).
  - fr1: the robust edge cost is lowest at τ = −16 ms for gap 1 (median rotation error 0.52° → 0.31°), −14 ms for gap 3 (0.75° → 0.54°), −12 ms for gap 10 (1.14° → 1.00°) and −6 ms for loops (0.974° → 0.949°). The rotation-only optima lie at −14…−18 ms (gap edges) and −4…−10 ms (loops).
  - fr3: −10 ms for all sets (gap 3: 0.387° → 0.350°; loops: 0.556° → 0.525°).
  - So after TUM's 20 ms correction, the colour images still match the mocap ≈ 14 ms (fr1) / 10 ms (fr3) before their timestamps.
- **Consistency with the project:** s02 (pixel placement) found method poses best when advanced by +5…+10 ms on fr1 and 0…+5 ms on fr3 — same direction, smaller because positions mix in the depth timing. The project's "13–17 ms early" figure is consistent with this.
- **Why short-edge rotations matter:** `s00_diag` Part B (gap 3, reproj_all) shows that the direct and chained edges agree to 0.35° while both miss the reference by ≈ 1.0° (ratio 0.06). Much of the short-edge "error" is shared against the reference, and timing is part of it.
- **Size of a pure timing error:** RMS speed 0.505 m/s and 40.6°/s on fr1 → 14 ms ≈ 7.1 mm / 0.57°. fr3: 0.267 m/s, 17.0°/s.

### How much of the trajectory floor timing explains [M]

| trajectory (fr1 unless stated) | as is | best image–mocap τ | + depth at colour time | both |
|---|---|---|---|---|
| B1 on Clean, centre RMSE | 1.90 cm | 1.88 (τ +4 ms) | 1.75 (1.78 with image-only motion) | 1.73 |
| B1 on Clean, rotation RMS | 1.19° | 1.01° (τ −14 ms) | 1.14° | 0.93° |
| image-only (edges + loops), SE(3)-aligned | 2.04 cm | 2.03 | 1.79 | 1.76 |
| NF final k3, centre / rotation | 1.97 cm / 0.80° | 1.96 / 0.58° | – | – |
| fr3 B1, centre | 1.39 cm | 1.39 | 1.26 | 1.27 |

Timing explains ≈ 10 % of the centre floor and ≈ 20 % of the rotation floor on fr1. On the scale, depth-at-colour-time moves κ from −1.66 % to −1.35 % (mocap motion) or −1.41 % (image-only motion).

### A reference-side frame offset [M], cause [INF]
- On fr1, image relative rotations equal dRᵀ R_g dR with **dR = 1.98°** (rotation vector −1.86°, −0.69°, −0.03°).
  - It is consistent across edge sets: 1.74° from gap edges alone, 2.00° from loops alone.
  - Removing it makes the per-axis rotation slopes uniform: (1.002, 0.964, 1.017) → (1.002, 0.988, 0.990).
- fr3: 0.74°.
- **Link to the principal point:** with ROS-default intrinsics the fr1 x part shrinks from −1.86° to −0.20°. The 15.8 px cy difference (255.3 vs 239.5) corresponds to ≈ 1.75°. On fr3, moving cy to 239.5 makes the x part *larger* (0.70° → 1.33°).
  - [INF] fr1's mocap camera frame agrees with a principal point near cy ≈ 239.5, not TUM's own calibrated 255.3. Either fr1's hand-eye calibration was done with different intrinsics, or the calibrated cy is off; these data cannot tell which.
- **Impact on trajectories:**
  - Image-only trajectory: removing dR cuts its SE(3)-aligned rotation RMS from 2.11° to 1.25°. Removing dX (dR plus lever arm) cuts the centre error from 2.04 to 1.78 cm.
  - Prior-anchored B1 and NF do not carry the offset (mean camera-frame rotation offset −0.43° and +0.23°; `s00_diag` Part D). It does not explain their floor.

---

## 4. Fixable vs irreducible, and what a fix would require (Q4)

**fr1 floor split** (B1 on Clean, 1.90 cm; image-only SE(3) 2.04 cm; Clean scale fit 2.32 cm) [M] / [INF]:

| source | fixable how | share |
|---|---|---|
| WP2 preprocessing (undistortion, registration, association) | – | ≈ 0 (raw-depth variant equal; registration confirmed) |
| Published calibration (ds, ROS intrinsics) | – | ≈ 0; the alternatives are worse overall |
| Colour–depth asynchrony (documented by TUM) | GT-free, method side | B1 −0.12 cm (−6 %); image-only −0.17 cm; κ −1.66 → −1.41 % (scale-fit shift 2.32 → 1.98 cm) |
| Image–mocap offset ≈ 14 ms | evaluation side only | centre ≤ 0.03 cm; rotation −0.18° (B1) / −0.22° (NF) |
| Remaining scale ≈ 1.4 % | only with a reference-derived constant | ≈ 0.1 cm of B1 (SE(3) 1.87 → Sim(3) 1.75 cm); the whole of the Clean scale-fit shift (−1.35…−1.41 % ≈ 1.9–2.0 cm about frame 0, 1.2 cm about the centroid) |
| Frame offset 2° + ≈ 1 cm lever arm | evaluation side only | image-only rotation 2.11 → 1.25°, centre −0.26 cm; none for B1 / NF |
| **Unexplained** | – | **B1 ≈ 1.6 cm (≈ 85 %); image-only ≈ 1.6 cm** |

[INF] The unexplained part is of the order of TUM's own stated reference accuracy ("lower than 10mm and 0.5deg" absolute), plus image-side errors this diagnostic did not separate: rolling shutter, depth noise, lens-model residuals. The fr1 scale alone (1.4 % over a 0.87 m RMS radius ≈ 1.2 cm) already exceeds that 10 mm budget at the extremes.

**What a fix would require** [INF]:
- **Changing WP2 preprocessing for all rounds with published values:** not worth it. Nothing published improves fr1, ROS intrinsics degrade edges on both scenes, and comparability with earlier rounds would be lost.
  - The only preprocessing-level scale fix is a reference-derived fr1 depth constant (≈ × 1.014; ≈ 1.000 for fr3), declared as a *dataset calibration* (ORB-SLAM2 used DepthMapFactor 5208 for fr2).
  - Cost: regenerate every fr1 condition and rerun every round.
  - Gain: the false 2.3 cm scale correction on Clean disappears; prior-anchored trajectories gain ≈ 0.1 cm.
- **Method-side calibration constant:** the same number inside the method is still reference-derived. It is only defensible as a per-dataset calibration frozen before the formal runs and applied to all methods. The cheaper consistent choice is what E1 already does: keep κ = 0 on fr1, or gate any scale fit at |κ| > ≈ 2 %. The fr1 L4 scale drift (1.62 %) is indistinguishable from the inherent −1.35…−1.66 %.
- **GT-free method-side improvement (optional):** look depth up at the colour time. Use the per-frame timestamp offset plus a constant (−14 ms; estimable without the reference by edge alignment with image-only flow) and image-only motion. It is cheap and changes no data; the gains are in the table above (edge errors −10…−30 %, B1 −0.12 cm, κ bias −0.25 points).
- **Evaluation:** treat ≈ 1.6–1.8 cm (fr1 centre) and ≈ 1° (rotation) as the practical floor for image-based corrections on fr1. Rotation comparisons are ≈ 0.2° pessimistic because of the 14 ms offset.

---

## 5. Limits and open points
- **Single seed and scene pair:** RANSAC seed k3 only. s05 showed seeds change the ratio by < 0.003.
- **Timing model uses the reference:** the colour–depth regression uses mocap-predicted image velocity (the GT-free version was not run). The "image-only motion" depth correction is GT-free, but its δ model came from that regression.
- **The ≈ 1.4 % fr1 residual is not decomposed:** depth scale, focal length, mocap scale and hand-eye remain inseparable with this data.
- **Rolling shutter not modelled.**
- **NF (photometric) final cameras carry a constant shift along the camera's −z axis:** −1.38 cm on fr1 and −1.96 cm on fr3 (`s00_diag` Part D). On fr3, Sim(3) alignment cuts NF's error from 1.65 to 0.77 cm. Not explained here; worth a separate look (magnification vs focal / scale).

---

## 6. Files
- **Code** (`F:\Temp\claude\s\844278073277\scratchpad\floor_diag\`):

  | script | purpose |
  |---|---|
  | `fd_common.py` | shared helpers |
  | `s0_verify_prep.py` | Q1 re-derivation |
  | `s1_variants.py` | edges per variant |
  | `s1_check_repro.py` | reproduction check |
  | `s2_report_variants.py` | ratios, rotation, speed, trajectories |
  | `s2b_handeye.py` | scale / hand-eye fit |
  | `s3_registration_timing.py`, `s3b_static_field.py` | depth–colour registration and timing |
  | `s4_time_offset.py` | image–mocap τ |
  | `s5_floor_decomp.py`, `s5b_rightmult.py` | frame-offset floor |

- **Outputs:** `out/*.json` and `out/*.log` in that folder (e.g. `s2_fr1_<variant>.json`, `s2b_handeye_fr1_prep.json`, `s3_regtime_fr1.json`, `s3b_static_fr1.json`, `s4_time_fr1.json`). The fr1 depth-factor variants are only in `out/s2_fr1_b.log`.
- **Raw fr1 copy:** `raw/rgbd_dataset_freiburg1_desk/`. TUM paper text: `dl_pdf/`.
- **Project inputs** (read only): `experiments/wp4-v4-pilot/data/tool/` (packages, match cache), `outputs/loops/`, `outputs/diag_*_clean_k3.*`, `outputs/time_shift.json`, `outputs/backends/scale_check.json`; `WP2/vamr_scripts/wp2v2_for_wp4/data/<scene>/{split,undist}.json`.
