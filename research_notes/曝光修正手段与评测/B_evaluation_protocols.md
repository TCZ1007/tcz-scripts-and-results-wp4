# B — Evaluation protocols for novel-view synthesis when training images vary in exposure / appearance (NeRF, 3DGS, GS-SLAM)

Conventions used in these notes:
- **Neutral** = render the held-out view with zero / identity per-image correction (the project's protocol). **Mean** = render with the average of the learned per-image codes or gains. **P1** = NeRF-W protocol: fit the held-out image's appearance code on one half of the GT image and score the other half. **P2** = fit or encode appearance from the full GT image that is then scored. **CC** = colour-correct the render against the GT (per-channel affine, 3×3 + bias, or quadratic) before computing metrics. **GT-free predicted** = appearance predicted without the held-out image's pixels (learned controller, interpolation of neighbouring frames, pose-conditioned network, or metadata).
- "[code]" marks behaviour checked in the official repository, not only in the paper. "(snippet)" marks a fact seen only in a search-result excerpt, not on a fetched page.
- Numbers are copied from the cited table. Lines marked "derived" are my arithmetic on those numbers. Items under "Inferences" are my reasoning, not claims made by the sources.
- Project numbers (per-image gain model −1.6 dB on clean data under neutral scoring; time-interpolated gains +0.2–0.4 dB over no exposure model; time interpolation falls to about 17–18 dB on injected i.i.d. per-frame exposure noise of up to ±1.27 EV; a smoothed estimate ≈ neutral) come from the task brief. Facts already collected in the [trust-mask report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>) and in [C_gauge_and_evaluation.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/C_gauge_and_evaluation.md>) are cited, not collected again. These include the pose-TTO protocols of BARF, NoPe-NeRF, CF-3DGS and Robust GS, the SLAM training-view PSNR tables, and the 0.263 dB rerun spread.

---

## 1. Which protocols are in use for held-out views when per-image appearance was learned, and how common is each?

### Takeaway
Six families of protocol are in use.
1. **Neutral, zero or mean code.** This is the default eval behaviour of nerfstudio, gsplat and BilaRF, and of the "baseline" rows in PPISP.
2. **P1, fitting on half of the test image.** This is the de-facto standard on Photo Tourism: NeRF-W, NerfBaselines (official), WildGaussians, Splatfacto-W, the Block-NeRF ablation, and the nerfstudio paper. The official 3DGS repo has a variant in which the left halves of the test images enter training.
3. **P2, conditioning on the full test image.** Used by GS-W, WE-GS, encoder-based methods such as Ha-NeRF, and ADOP's test refinement.
4. **Per-image CC before metrics.** Used by the RawNeRF / mip-NeRF 360 codebase and BilaRF; PPISP reports it as a secondary column; it is optional in gsplat and in nerfstudio 1.1.5 splatfacto.
5. **Metadata.** HDR-NeRF, Block-NeRF and ADOP use exposure time / ISO, as do gsplat (EXIF) and PPISP as an option.
6. **Scoring training views.** SLAM papers do this, e.g. Splat-SLAM scores keyframes after per-keyframe exposure compensation.

I found no survey that counts how often each protocol is used, so prevalence below is qualitative.

### Cited Findings
**Neutral / zero / mean appearance at evaluation**
- nerfstudio v1.1.5 nerfacto has `use_average_appearance_embedding: bool = True`, documented as "Whether to use average appearance embedding or zeros for inference" [code] — [nerfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/nerfacto.py). During training the embedding is looked up by `camera_indices`. At inference the field uses either the mean of all learned embeddings or zeros, and `camera_indices` is not used for appearance [code] — [nerfacto_field.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/fields/nerfacto_field.py).
- nerfstudio v1.1.5 splatfacto has no appearance embedding. Its optional bilateral grid ("handle the ISP changes in the image space") is applied only under `if self.config.use_bilateral_grid and self.training:`, so at eval the raw render is scored. The grid's TV loss is also training-only. At eval the camera optimizer is bypassed (`optimized_camera_to_world = camera.camera_to_worlds`) [code] — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py).
- gsplat's `simple_trainer.py` renders validation images with `frame_idcs=None,  # For novel views, pass None (no per-frame parameters available)`. The bilateral-grid slice is skipped when `frame_idcs` is None. The appearance-embedding module (`app_opt`) receives `None` as `embed_ids`. For PPISP the per-frame index is None, but `camera_idx` is still used [code] — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py).
- PPISP (CVPR 2026 oral) states: "novel views use zero per-frame corrections" when its controller is omitted ("w/o ctrl."), and "our baselines do not support appearance compensation for novel views" — [PPISP arXiv 2601.18336](https://arxiv.org/html/2601.18336); venue: [CVPR 2026 oral listing](https://cvpr.thecvf.com/virtual/2026/oral/40274).
- BilaRF renders novel views without the per-view grids: "After training, we can directly render NeRF without those bilateral grids" — [BilaRF](https://arxiv.org/html/2406.00448).
- NeRF-W says that setting the embedding to zero or to the mean of the training embeddings gives structurally plausible renders that "fail to match the appearance of the ground truth" — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268).
- In the nerfstudio paper, the Mip-NeRF 360 comparison (Table 1) evaluates nerfacto "without pose optimization or per-image appearance embeddings". The 7/8 train, 1/8 test split there "does not include camera pose optimization" — [Nerfstudio paper](https://ar5iv.labs.arxiv.org/html/2302.04264).

**P1: appearance fitted on half of the GT image, other half scored**
- NeRF-W optimises the embedding on "the left half of each ground-truth image" and computes metrics on the right half. This "enables NeRF-A and NeRF-W to adapt the scene's appearance without directly optimizing held-out pixels." The NRW baseline keeps its original scheme ("To remain comparable to prior results, we replicate the evaluation scheme as originally published"). Test photos were selected "without transient phenomena or extreme photometric effects" — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268).
- NerfBaselines: "Protocol P1 is the official NerfBaselines one (NeRF-W)". The appendix splits the image into a left half rounded up and a right half rounded down — [NerfBaselines](https://arxiv.org/html/2406.17345).
- WildGaussians on Photo Tourism: "the image appearance embedding is optimized on the left half of the image. The metrics are then computed on the right half." The vector is initialised to zeros and optimised with Adam "while keeping everything else fixed". Appendix: 128 Adam steps at learning rate 0.1; the extracted text duplicates the digits, an extraction artifact. On NeRF On-the-go "there is no test-time optimization" — [WildGaussians](https://arxiv.org/html/2407.08447).
- Splatfacto-W: "we optimize an embedding on the left half of each test image and report the metrics on the right half"; it uses the same test sets as NeRF-W — [Splatfacto-W](https://arxiv.org/html/2407.12306).
- Block-NeRF ablation: "the appearance embeddings being optimized on one half and tested on the other" — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263).
- Nerfstudio paper, Nerfstudio-dataset ablation: the authors "adopt a test-time optimization procedure for the evaluation". Adam first optimises the evaluation camera poses, which are then fixed, then "we randomly select either the left or right side of the evaluation image and optimize the appearance code." Metrics are computed "with the optimized camera pose and appearance embedding", and the paper does not say whether on the full image or on the other half. "10% of the images chosen at equal intervals were used for evaluation" — [Nerfstudio paper](https://ar5iv.labs.arxiv.org/html/2302.04264).
- Official 3DGS (graphdeco) `--train_test_exp`: exposure compensation optimises "a 3x4 affine transform for each image" and "is not applied during real-time navigation". Test images are evaluated "using only their right halves", and such metrics "are not comparable to those from models trained without it" — [3DGS results.md](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/results.md), [3DGS README](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/README.md). In code, `train_cam_infos = [c for c in cam_infos if train_test_exp or not c.is_test]` puts every test camera into the training list. The test camera's training copy has its right half zeroed in the alpha mask; its test copy has its left half zeroed [code] — [dataset_readers.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/scene/dataset_readers.py), [cameras.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/scene/cameras.py).

**P2: full test image used to obtain appearance**
- NerfBaselines names GS-W and WE-GS as methods that "optimize the representation on the full test images" — [NerfBaselines](https://arxiv.org/html/2406.17345).
- WildGaussians reports GS-W under P1, so its numbers differ from the original work "(which conditioned on full test images)" — [WildGaussians](https://arxiv.org/html/2407.08447).
- Ha-NeRF encodes each test image's appearance with a learned encoder and uses no test images during training; in its main comparison only NeRF-W optimises on the left half of each test image (snippet) — [Ha-NeRF](https://ar5iv.labs.arxiv.org/html/2111.15246). Its supplement describes the NeRF-W baseline as taking test appearance "from another image with the same appearance" (snippet) — [Ha-NeRF supplemental](https://openaccess.thecvf.com/content/CVPR2022/supplemental/Chen_Hallucinated_Neural_Radiance_CVPR_2022_supplemental.pdf).
- ADOP: "we do a realignment and exposure estimation of the test images after training has been completed". This is test refinement (TR) of the test frames' pose and exposure. The paper does not say that any part of the test image is withheld from the fit — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635).

**CC: colour correction fitted against GT before metrics**
- multinerf (the mip-NeRF 360 / Ref-NeRF / RawNeRF codebase) computes both `metric_harness(rgb, rgb_gt)` and `metric_harness(rgb_cc, rgb_gt)` for every test image. It writes `metric_cc_{name}` files next to the plain metrics. The CC function is `image.color_correct`, or `raw_utils.match_images_affine` when `eval_raw_affine_cc` is set [code] — [multinerf eval.py](https://raw.githubusercontent.com/google-research/multinerf/main/eval.py).
- multinerf `color_correct(img, ref, num_iters=5, eps=0.5/255)` fits a second-degree **cross-channel** polynomial (quadratic, linear and bias terms) by per-output-channel least squares, in 5 iterations. It drops pixels outside [eps, 1−eps] in either image and recomputes the mask each pass [code] — [multinerf image.py](https://raw.githubusercontent.com/google-research/multinerf/main/internal/image.py).
- BilaRF: "we calculate a per-channel affine transformation to align the output color tints with the ground truth tints", following "the evaluation protocol in" RawNeRF and mip-NeRF 360. The reason given: "Due to the per-view ISP enhancements in our dataset, there is color tint bias among ground truth images and the output" — [BilaRF](https://arxiv.org/html/2406.00448).
- PPISP reports "PSNR computed after affine color alignment, following RawNeRF" (PSNR-CC) next to plain PSNR, and describes RawNeRF's step as "channel-wise affine alignment" — [PPISP](https://arxiv.org/html/2601.18336).
- gsplat has `use_color_correction_metric: bool = False` ("Compute color-corrected metrics (cc_psnr, cc_ssim, cc_lpips) during evaluation") and `color_correct_method: Literal["affine", "quadratic"] = "affine"` [code] — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py).
- nerfstudio v1.1.5 splatfacto has `color_corrected_metrics: bool = False` ("If True, apply color correction to the rendered images before computing the metrics"), using `color_correct` imported from `nerfstudio.model_components.lib_bilagrid`. When the flag is set, `get_image_metrics_and_images` adds `cc_psnr`, `cc_ssim` and `cc_lpips` to the plain metrics [code] — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py).

**Metadata (EXIF / exposure time) for held-out views**
- HDR-NeRF reads exposure time Δt from EXIF and feeds it to the tone mapper. Each training view's exposure is drawn from {t1, t3, t5}. LDR-OE scores the exposures seen in training (t1, t3, t5) and LDR-NE the novel exposures (t2, t4). Test views come from 17 held-out poses — [HDR-NeRF](https://ar5iv.labs.arxiv.org/html/2111.14451).
- Block-NeRF feeds "γPE(shutter speed×analog gain/t)" with t = 1000, positional encoding with 4 levels, to the appearance branch — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263).
- ADOP initialises exposure from f-number, exposure time and ISO when metadata exists, otherwise from zero — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635).
- gsplat has `load_exposure: bool = True` ("Load EXIF exposure metadata from images (if available)"). At eval it passes the val image's `exposure`, with the comment "Exposure metadata is available for any image with EXIF data (train or val)" [code] — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py).
- PPISP can concatenate "Optional scalar controls (e.g., exposure compensation or EXIF-derived biases)" to the controller's regressor input — [PPISP](https://arxiv.org/html/2601.18336).

**Scoring on training views (SLAM)**
- Splat-SLAM: "we report PSNR, SSIM and LPIPS on the rendered keyframe images against the sensor images". It uses "exposure compensation by optimizing an affine transformation for each keyframe". Its supplement says "By default, MonoGS does not evaluate the rendering error on the mapped keyframes" and does not apply exposure compensation at eval, and "To compare our results fairly to MonoGS, we implement these details and run the experiments with these settings enabled." TUM fr1/desk PSNR: Splat-SLAM 25.61 dB, MonoGS 19.67 dB; full table in the earlier C notes — [Splat-SLAM](https://arxiv.org/html/2405.16544).
- MonoGS default evaluation [code]: every 5th frame, skipping keyframes (`if idx in kf_indices: continue`). No `exposure_a` / `exposure_b` is applied to the render. PSNR is masked with `gt_image > 0`; SSIM and LPIPS are unmasked — [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py). However, tracking optimises `exposure_a` and `exposure_b` (lr 0.01) jointly with the pose deltas for every frame [code] — [MonoGS slam_frontend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_frontend.py).

**Relighting benchmark (NeRF-OSR)**
- NeRF-OSR provides "Low Dynamic Range (LDR) ground truth environment maps" per capture session; "The benchmark test relighting three of these scenes" — [NeuSky](https://ar5iv.labs.arxiv.org/html/2311.16937). LumiGauss "followed the protocol from NeRF-OSR using ground truth environment maps" and computes metrics on masked regions using the dataset's test-image masks (snippet) — [LumiGauss](https://arxiv.org/pdf/2408.04474).

### Inferences
- The project's scoring (reference pose, neutral appearance) matches what PPISP calls "zero per-frame corrections" and what nerfstudio 1.1.5 splatfacto and gsplat do by default at eval. It is a recognised protocol, not an idiosyncratic one. It differs from nerfacto's default, which renders with the **mean** embedding. For a per-image log-gain model, zero and mean coincide only if the gains are constrained to zero mean. Otherwise the scene radiance absorbs the mean gain, and the neutral render is offset from the average training frame by that amount. The report should state which of the two the project uses and whether a zero-mean gauge was applied.
- Qualitative prevalence: P1 is close to universal on Photo Tourism after NeRF-W. Neutral is the de-facto default in software and in standard 3DGS benchmark rows (Mip-NeRF 360, Tanks & Temples), where per-image models are usually switched off. CC is the norm in raw/ISP and bilateral-grid papers. Metadata appears where it exists (HDR brackets, driving logs). SLAM papers mostly score training keyframes.
- nerfstudio 1.1.5 already ships the CC diagnostic, so the project could obtain a CC column from the same checkpoints without new training. This is a code-reading inference: I did not check that `ns-eval` writes `cc_*` keys to its JSON.

### Gaps
- No quantitative survey of protocol prevalence was found. The counts above are illustrative, not exhaustive.
- The exact form of nerfstudio's `lib_bilagrid.color_correct` (affine or quadratic) was not checked; gsplat's default is affine. Neither was multinerf's default value of `eval_raw_affine_cc`, nor whether camp_zipnerf's eval computes CC metrics like multinerf.
- I did not verify whether 3DGS `train.py` restricts the left-half supervision of test images to the exposure parameters or lets it update the Gaussians as well. The dataset code alone puts test cameras into the training list.
- MonoGS's eval renders the stored `frame` object; whether that carries the tracked or the GT pose was not confirmed from the fetched file.
- NeRF-OSR: I could not confirm whether any per-image scale or colour alignment is applied before the relighting metrics. NeRF-OSR's own Site-1 PSNR differs across paper versions (16.65 vs 18.72, snippet; NeuSky's table lists 19.34) — [NeRF-OSR](https://arxiv.org/pdf/2112.05140).
- The Image Matching Challenge documentation was not examined. Photo Tourism's NVS split comes from NeRF-W, and I found no NVS protocol guidance from IMC itself.

---

## 2. How much does the protocol choice change the reported numbers?

### Takeaway
For one trained model, the choice of protocol alone moves PSNR by about 0.5–4 dB, and it can reorder methods:
- Full-image vs half-image fitting: +1.4 to +3.9 dB.
- GT-fitted CC vs plain: −0.35 to +4.2 dB.
- ADOP-style test refinement: +0.6 to +1.6 dB.
- Exposure metadata on bracketed captures: about +16 dB.

When held-out views are scored neutrally, **per-frame appearance models routinely score 1–3 dB (GLO up to 6.4 dB) below the same backbone without any appearance model**. The only exceptions are on data with strong per-image ISP changes (BilaRF's dataset). The project's −1.6 dB on clean data is a typical value, not an outlier.

### Cited Findings
**P1 → P2, NerfBaselines on Photo Tourism** (mean of Trevi, Brandenburg and Sacre Coeur, PSNR / SSIM / LPIPS-Alex; P1 → P2) — [NerfBaselines](https://arxiv.org/html/2406.17345)

| Method | P1 → P2 | Rank P1 → P2 |
|---|---|---|
| WildGaussians | 24.56 → 25.96 / 0.851 → 0.855 / 0.179 → 0.177 | 1 → 3 |
| gsplat | 23.66 → 26.28 / 0.857 → 0.872 / 0.162 → 0.156 | 2 → 1 |
| Scaffold-GS | 23.50 → 25.97 / 0.854 → 0.862 / 0.170 → 0.164 | 3 → 2 |
| NeRF-W (re-impl.) | 21.75 → 25.61 / 0.790 → 0.806 / 0.268 → 0.251 | 4 → 4 |
| GS-W | 21.38 → 23.55 / 0.817 → 0.830 / 0.213 → 0.200 | 5 → 6 |
| K-Planes | 21.10 → 23.98 / 0.761 → 0.778 / 0.313 → 0.292 | 6 → 5 |

- Derived PSNR gains from P2: +1.40, +2.62, +2.47, +3.86, +2.17 and +2.88 dB. The paper: "this protocol change has a large impact when only one method uses P2. Interestingly, the order changes when all methods use P2". SSIM and LPIPS are "more robust to the change of the protocol", and the LPIPS ranking is "kept the same" — [NerfBaselines](https://arxiv.org/html/2406.17345).
- Effects of other protocol details in NerfBaselines: manual downscaling raised Mip-NeRF 360 PSNR by about 0.2–0.3 dB for most methods, and uint8 rounding changes PSNR by about ±0.02 dB — [NerfBaselines](https://arxiv.org/html/2406.17345).

**Plain PSNR vs PSNR-CC for the same model, and neutral per-frame models vs vanilla (PPISP Table 1)** — [PPISP](https://arxiv.org/html/2601.18336)

| Dataset, backbone | Vanilla | + BilaRF | + ADOP | + GLO | + PPISP w/o ctrl | + PPISP w/ ctrl |
|---|---|---|---|---|---|---|
| Mip-NeRF 360, 3DGUT | 27.74 / 27.65 | 24.97 / 26.64 | 26.42 / 27.75 | – | 27.55 / 28.02 | 28.15 / 28.06 |
| Mip-NeRF 360, 3DGS | 27.67 / 27.54 | 25.46 / 26.48 | 26.51 / 27.49 | 21.26 / 23.23 | – | 27.97 / 27.87 |
| Tanks & Temples, 3DGUT | 22.86 / 23.46 | 19.78 / 23.46 | 20.28 / 24.20 | – | 21.52 / 24.87 | 24.62 / 25.25 |
| Tanks & Temples, 3DGS | 23.08 / 23.73 | 20.58 / 23.34 | 20.63 / 24.28 | 18.74 / 20.95 | – | 24.36 / 25.16 |
| BilaRF data, 3DGUT | 22.60 / 23.57 | 21.41 / 25.63 | 22.95 / 25.73 | – | 24.08 / 26.16 | 24.12 / 25.92 |
| Waymo, 3DGUT | 25.56 / 25.21 | 21.83 / 23.66 | 24.28 / 25.18 | – | 25.03 / 25.46 | 25.69 / 25.48 |
| PPISP-Auto, 3DGS | 22.29 / 22.42 | 20.92 / 22.37 | 20.22 / 22.49 | 19.62 / 20.53 | – | 22.86 / 23.17 |

(Cells are PSNR / PSNR-CC. Zip-NeRF on Mip-NeRF 360: vanilla 27.80 / 27.64, + BilaRF 26.65 / 27.05, + PPISP 28.13 / 28.08. On the BilaRF dataset the 3DGS block reads 3DGS 22.55, + BilaRF 23.06, + GLO 21.76 PSNR. Both from the same table.)
- Derived, per-frame models under neutral PSNR minus vanilla:
  - BilaRF: −2.77 / −2.21 (Mip-NeRF 360, 3DGUT / 3DGS), −3.08 / −2.50 (Tanks & Temples), −3.73 (Waymo), −1.37 (PPISP-Auto). The exceptions are on BilaRF's own strongly ISP-varying data: −1.19 (3DGUT) and +0.51 (3DGS).
  - ADOP: −1.32 / −1.16, −2.58 / −2.45, −1.28, −2.07; on the BilaRF data +0.35 (3DGUT).
  - GLO: −6.41 (Mip-NeRF 360), −4.34 (Tanks & Temples), −2.67 (PPISP-Auto).
  - PPISP w/o ctrl: −0.19 (Mip-NeRF 360), −1.34 (Tanks & Temples), −0.53 (Waymo).
- Derived, PSNR-CC minus PSNR across Table 1: from −0.35 dB (vanilla 3DGUT, Waymo) to +4.22 dB (BilaRF, BilaRF data). Vanilla models gain −0.35 to +0.97 dB; per-frame models gain +0.4 to +4.2 dB.
- Derived rank flips between the two metrics: on Tanks & Temples (3DGS) vanilla beats ADOP 23.08 vs 20.63 in PSNR but loses 23.73 vs 24.28 in PSNR-CC. On the BilaRF data (3DGUT) vanilla beats BilaRF 22.60 vs 21.41 in PSNR but loses 23.57 vs 25.63 in PSNR-CC.
- PPISP Table 5 (Tanks & Temples, 3DGUT), training-view vs novel-view PSNR: BilaRF 26.87 vs 19.78, a derived drop of 7.09 dB; PPISP 25.85 vs 24.62, a drop of 1.23 dB. The paper attributes this to BilaRF's grids being "learned independently for each frame, providing a high modeling capacity", while PPISP "intentionally has limited capacity to prevent overfitting" — [PPISP](https://arxiv.org/html/2601.18336).

**Plain sRGB vs CC in the bilateral-grid paper (BilaRF Table 1, novel views)** — [BilaRF](https://arxiv.org/html/2406.00448)
- PSNR sRGB → CC:
  - ZipNeRF 23.07 → 25.17
  - ZipNeRF w/ GLO 23.15 → 26.54
  - ZipNeRF w/ AGLO 22.16 → 25.39
  - HDRNeRF 22.56 → 24.03
  - LLNeRF 18.37 → 21.71
  - BilaRF 23.83 → 27.53
- Derived: CC adds 1.47–3.70 dB. BilaRF's margin over ZipNeRF grows from +0.76 dB (sRGB) to +2.36 dB (CC). AGLO moves from 5th to 3rd place.
- In the main table SSIM and LPIPS appear only after CC, e.g. BilaRF 0.8696 / 0.1336; the appendix table also lists per-scene values — [BilaRF](https://arxiv.org/html/2406.00448).

**Test-time refinement on the test image (ADOP Table 4, pose plus exposure re-estimation)** — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)
- PSNR / LPIPS without → with TR:
  - Train: 21.62 → 23.19 / 0.1603 → 0.1438
  - Lighthouse: 22.44 → 23.04 / 0.1536 → 0.1439
  - M60: 25.07 → 25.84 / 0.1344 → 0.1189
- Derived: +0.60 to +1.57 dB.

**Metadata for held-out views**
- PPISP Table 3, PSNR / PSNR-CC. The extracted row-to-checkmark alignment is slightly ambiguous.
  - HDR-NeRF data: 3DGUT 17.81 / 27.37; + ADOP 15.49 / 24.14 → with metadata 31.27 / 36.10; + PPISP 17.86 / 27.78 → with metadata 34.30 / 37.10.
  - PPISP data: 12.44 / 18.59; ADOP 13.36 / 17.34 → 20.44 / 21.60; PPISP 14.69 / 21.19 → 21.69 / 21.94.
  - Derived: metadata adds +15.8 to +16.4 dB on bracketed HDR-NeRF data. Without metadata, the PSNR-CC − PSNR gap is about 9.6–9.9 dB.
  - Source: [PPISP](https://arxiv.org/html/2601.18336).
- HDR-NeRF Table 1, real scenes, PSNR / SSIM / LPIPS:
  - NeRF with no exposure handling: 14.95 / 0.661 / 0.308 (LDR-OE).
  - NeRF-W with five appearance vectors, one per exposure setting: 28.55 / 0.927 / 0.094 (OE) and 28.64 / 0.923 / 0.089 (NE).
  - HDR-NeRF with known Δt: 31.63 / 0.948 / 0.069 (OE) and 31.43 / 0.943 / 0.069 (NE).
  - NeRF-GT upper bound: 34.55 / 34.59.
  - Source: [HDR-NeRF](https://ar5iv.labs.arxiv.org/html/2111.14451).
- Block-NeRF ablation on Alamo Square under P1, PSNR / SSIM / LPIPS:
  - Full: 23.60 / 0.649 / 0.417
  - − Exposure: 23.55 / 0.649 / 0.418
  - − Appearance: 20.13 / 0.611 / 0.458
  - − Pose opt.: 23.05 / 0.625 / 0.442
  - mip-NeRF: 17.86 / 0.563 / 0.509
  - Source: [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263).

**Appearance model on vs off, same protocol**
- Nerfstudio paper Table 2 (Nerfstudio dataset; TTO of pose plus appearance on a random half), PSNR / SSIM / LPIPS:
  - nerfacto default: 20.99 / 0.663 / 0.389
  - w/o pose: 20.93 / 0.659 / 0.393
  - **w/o app: 22.65 / 0.672 / 0.406**
  - w/o pose & app: 22.53 / 0.671 / 0.411
  - Derived: removing appearance embeddings gains **+1.66 dB** PSNR while LPIPS worsens. The authors: "disabling the appearance embeddings ("w/o app") leads to an improvement in PSNR and SSIM", but the "w/o app" model produces blurry "floater" artifacts because "the model overfits to small discrepancies in lighting conditions in the training data". Metrics mislead "due to the fact that held-out evaluation images are close to the training images".
  - Source: [Nerfstudio paper](https://ar5iv.labs.arxiv.org/html/2302.04264).
- WildGaussians Table 3/4 under P1:
  - Photo Tourism: full 24.63 / 0.851 / 0.179 vs w/o appearance modeling 18.47 / 0.794 / 0.241 (derived −6.16 dB).
  - NeRF On-the-go high occlusion, where there is no test-time optimisation and little appearance change: 23.03 vs 22.80 (derived −0.23 dB).
  - Source: [WildGaussians](https://arxiv.org/html/2407.08447).
- NeRF-W Table, Brandenburg Gate PSNR / MS-SSIM / LPIPS: NeRF 21.05 / 0.895 / 0.208; NeRF-A 27.96; NeRF-U 19.49; NeRF-W 29.08 / 0.962 / 0.110. NeRF-A and NeRF-W use P1; the paper does not state the protocol for NeRF and NeRF-U — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268).
- Driving: a 2025 paper that unifies appearance codes and bilateral grids reports novel-view PSNR (Table 3) — [arXiv 2506.05280](https://arxiv.org/html/2506.05280v2):
  - Waymo: "Baseline" 26.40, w/ appearance codes 26.44, w/ bilateral grid 21.51, theirs 26.55.
  - NuScenes: 23.74 / 23.74 / 23.60 / 24.64.
  - The paper does not explain the low Waymo w/BG value (reconstruction PSNR 28.19), and it does not explicitly define "Baseline".
- HUGSIM, KITTI-360: w/o affine exposure transform 24.18 / 0.827 / 0.083 vs 24.52 / 0.833 / 0.081 with it (derived +0.34 dB) — [HUGSIM](https://arxiv.org/html/2412.01718).

### Inferences
- The project's −1.6 dB for a per-image gain model on clean data under neutral scoring falls inside the published range for the same situation on data without strong ISP changes: ADOP −1.2 to −2.6 dB, BilaRF −1.4 to −3.7 dB, nerfstudio's appearance embedding −1.66 dB even with half-image fitting. Two of the sources give a mechanism. Nerfstudio says the per-image model overfits small lighting differences; PPISP says per-frame high-capacity corrections overfit the training views. Under a neutral render, the canonical radiance is then offset from whatever appearance the held-out frame had. The likely remedy is the PPISP direction: a low-capacity, physically constrained model plus a GT-free predictor. Simply switching the metric to CC would hide the 1.6 dB rather than remove it.
- A GT-fitted CC would most likely erase most of the project's clean-data deficit. In PPISP Table 1, the BilaRF and ADOP rows relative to vanilla move to −1.1 to +0.7 dB under PSNR-CC on Mip-NeRF 360 and Tanks & Temples (derived; −1.6 to +2.2 dB across all datasets). A CC column is therefore a diagnostic of how much of the error is appearance, not evidence that the per-image model is harmless.
- The +0.2–0.4 dB of the project's time-interpolated gains is about the size of PPISP's controller gain over vanilla on Mip-NeRF 360 (derived +0.30 / +0.41 dB). It is also about the size of NerfBaselines' resolution-protocol effect (0.2–0.3 dB) and the project's own 0.263 dB rerun spread recorded in the trust-mask report. It needs paired-seed statistics before it is claimed as a gain.
- Numbers for "the same method" drift strongly across papers. NeRF-W's own Brandenburg PSNR is 29.08; the NeRF-W row in Splatfacto-W's table is 24.17; NerfBaselines' NeRF-W re-implementation averages 21.75 under P1. Splatfacto-W does not state per-row protocols. Its GS-W row (27.96 / 22.91 / 23.24, mean 24.70 derived) is far above NerfBaselines' GS-W under P1 (21.38) and even under P2 (23.55), so it is very likely not a P1 number. Cross-paper tables on Photo Tourism should therefore not be read as like-for-like.

### Gaps
- The graphdeco exposure-compensation statistics exist only as chart images (exposure_PSNR.png etc.), so their numbers could not be transcribed — [3DGS results.md](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/results.md).
- No paper found reports the same checkpoint under neutral and mean-embedding rendering side by side, so the zero-vs-mean effect size is unknown.
- No published effect size was found for P1 vs neutral on the same model, i.e. half-image fitting vs no fitting at all.

---

## 3. Which protocols are fair, which use test pixels or GT, and how do papers and benchmarks justify them?

### Takeaway
The protocols form a ladder by how much they use the held-out view:

| Level | Protocol | What it uses |
|---|---|---|
| 0 | Neutral / mean | Nothing |
| 0 | GT-free predictors (controller, interpolation, pose-conditioned MLP) | Training data plus the held-out view's pose or time |
| 1 | Metadata (EXIF exposure, ISO, timestamp) | Side information, not pixels |
| 2 | P1 | GT pixels from the same image, but not the scored half |
| 3 | P2 and GT-fitted CC | The scored pixels themselves |
| 4 | Training-view or partially-trained-view scoring | Test pixels inside training (SLAM keyframes, 3DGS `--train_test_exp`) |

NerfBaselines makes P1 official and treats P2 as a deviation. PPISP argues that every GT-based correction is "inherently flawed". CR-NeRF argues the opposite way: NeRF-W's own P1 fitting is an unfair advantage over encoder methods. No cross-benchmark standard exists; each benchmark has its own convention.

### Cited Findings
- NeRF-W justifies P1 as a way to "adapt the scene's appearance without directly optimizing held-out pixels" — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268).
- NerfBaselines treats P1 as official and P2 (fitting on the full test image, as in GS-W and WE-GS) as a protocol change with "a large impact when only one method uses P2" — [NerfBaselines](https://arxiv.org/html/2406.17345).
- CR-NeRF states that NeRF-W "optimizes its style embedding on test images since NeRF-W can not transfer to unseen test images directly. Thus, the comparison with NeRF-W is unfair" (snippet) — [CR-NeRF](https://arxiv.org/pdf/2307.08093). Ha-NeRF stresses that it "does not use any test images during training" and encodes test appearance with a learned encoder (snippet) — [Ha-NeRF](https://ar5iv.labs.arxiv.org/html/2111.15246).
- WildGaussians re-runs GS-W under P1 rather than quoting its full-image-conditioned numbers. It notes that the Photo Tourism and On-the-go test sets were "carefully chosen not to have any occluders" — [WildGaussians](https://arxiv.org/html/2407.08447).
- PPISP's critique of GT-based correction: "such protocols are inherently flawed as they: (i) deviate from real-world scenarios where GT novel views are unavailable, and (ii) conceal differences between methods by compensating for them through the corrective mapping". On PSNR-CC: "such comparison masks the differences between the methods", and it "assumes access to the GT target views, which are not available in practice". On its own design: "This design enables realistic and fair evaluation on novel views without access to ground-truth images" — [PPISP](https://arxiv.org/html/2601.18336).
- The same masking appears in PPISP's numbers. On Tanks & Temples, 3DGUT + BilaRF reaches exactly the vanilla PSNR-CC (23.46 vs 23.46) despite a 3.08 dB lower plain PSNR (19.78 vs 22.86, derived) — [PPISP](https://arxiv.org/html/2601.18336).
- BilaRF justifies CC by the dataset's per-view ISP "color tint bias among ground truth images and the output" — [BilaRF](https://arxiv.org/html/2406.00448).
- Nerfstudio paper justifies TTO by "the complexity of the appearance and pose modules". It warns that metrics can mislead because "held-out evaluation images are close to the training images" — [Nerfstudio paper](https://ar5iv.labs.arxiv.org/html/2302.04264).
- ADOP justifies TR as a way to "compensate errors of the initial reconstruction". It also notes that it outperforms the other methods even without TR — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635).
- 3DGS: metrics with `--train_test_exp` "are not comparable to those from models trained without it" — [3DGS results.md](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/results.md).
- SLAM: Splat-SLAM scores keyframes, which are training views of the map, against sensor images with per-keyframe exposure compensation. To compare "fairly" with MonoGS it switches MonoGS to the same keyframe-plus-exposure protocol — [Splat-SLAM](https://arxiv.org/html/2405.16544). MonoGS's default scores non-keyframes, so the map was not trained on them. Their pose and exposure, however, were optimised on their own pixels during tracking [code] — [MonoGS slam_frontend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_frontend.py), [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py).
- NeRF-OSR relighting uses ground-truth environment maps captured per session, i.e. lighting from a separate sensor, not from the test image's pixels — [NeuSky](https://ar5iv.labs.arxiv.org/html/2311.16937), [LumiGauss](https://arxiv.org/pdf/2408.04474) (snippet).

### Inferences
- Under this ladder, the project's neutral protocol sits at level 0 and is the strictest. It is also the only one consistent with the earlier work package, so it should remain the primary score.
- The time-interpolated gain uses the held-out frame's position in the sequence (its timestamp or index) but none of its pixels. That is level 0–1 information, available to any renderer that knows when the frame was captured, so it is defensible as a GT-free score. It is meaningful only for held-out frames interleaved within the training trajectory, which is the project's case. It is undefined for genuinely new viewpoints that have no timestamp, so it should be labelled "interpolation in time".
- A per-image CC (affine per channel, 6 parameters) fitted to the scored image is an **oracle**. In PPISP's data it can make a method with a 3 dB novel-view deficit look identical to vanilla. If reported, it must be labelled as using GT and must never be used for model selection or for thresholds.
- P1 is less leaky than CC because it scores unseen pixels. For a single global gain, though, the left half determines the right half almost completely: illumination is shared across the frame, so the appearance information leaks even though the pixels do not. For the project's 1–3-parameter gain model, P1 would be close to an oracle. This is an inference; I found no source that quantifies P1's leak for low-dimensional appearance models.
- SLAM rendering numbers on TUM (e.g. Splat-SLAM 25.61 dB on fr1/desk) are keyframe and training-view scores with per-keyframe exposure compensation. They are not comparable with the project's held-out neutral scores and should not be used as reference values without this caveat.

### Gaps
- No benchmark document was found that formally recommends a protocol for appearance-varying held-out views. NerfBaselines is the closest, and it covers Photo Tourism only.
- I found no statement of how Splat-SLAM handles exposure parameters for evaluated frames. Nor did I find any SLAM benchmark that scores truly held-out frames with neutral exposure.
- The project's own GT-leak test of B3 is out of scope here; this note covers evaluation protocols only.

---

## 4. Can a held-out view's appearance be predicted without its pixels, and how well does that work (especially for auto-exposure video)?

### Takeaway
Three GT-free routes exist.
1. **A learned content-based controller (PPISP).** It is the only route with solid quantitative evidence. It recovers most of the PSNR-CC gap on Mip-NeRF 360, Tanks & Temples and Waymo, but not where exposure was manually overridden (BilaRF data). It cannot predict bracketed exposures without metadata.
2. **Metadata.** It is decisive when available: about +16 dB on bracketed HDR-NeRF data.
3. **Neighbours in time or space.** Used in driving pipelines: temporal-proximity interpolation of per-frame bilateral grids, and pose-conditioned affine exposure. DyNeRF interpolates per-frame latent codes for in-between times. **None isolates the effect quantitatively**, and I found no paper that evaluates time interpolation of per-frame exposure for held-out frames of auto-exposure video.

The project's results fit the pattern: real auto exposure is predictable from neighbours (+0.2–0.4 dB), and i.i.d. injected noise is not (time interpolation collapses; smoothing reverts to the mean, which equals neutral).

### Cited Findings
**Learned predictor (PPISP controller)**
- The controller takes the rendered radiance **L** as input. A "coarse feature extractor (1×1 convolutions with pooling to a 5×5 grid)" feeds "a parameter regressor (an MLP with separate output heads)". It mirrors "the auto exposure and auto white balance mechanisms in conventional cameras". "We optimize this network on the training views and then directly apply it to the novel views during inference", with the reconstruction and per-camera ISP frozen and "the same photometric loss as in the initial phase", for 5k iterations — [PPISP](https://arxiv.org/html/2601.18336).
- Performance: "On most datasets, the controller achieves metrics close to those obtained after affine color alignment." Derived from Table 1, PSNR with controller vs PSNR-CC without controller, 3DGUT:
  - Mip-NeRF 360: 28.15 vs 28.02
  - Tanks & Temples: 24.62 vs 24.87
  - Waymo: 25.69 vs 25.46
  - BilaRF data: 24.12 vs 26.16
  - Source: [PPISP](https://arxiv.org/html/2601.18336).
- Derived controller gain over zero per-frame corrections (3DGUT): +0.60 (Mip-NeRF 360), +3.10 (Tanks & Temples), +0.66 (Waymo), +0.04 (BilaRF data). Per scene, caterpillar goes from 19.74 to 25.18 — [PPISP](https://arxiv.org/html/2601.18336).
- Failure modes: "The only notable discrepancy appears on the BilaRF dataset, likely due to the fact that this dataset contains some manual settings overrides (indicated by the metadata), which are not captured by our controller". When "the physical camera controls (e.g., shutter, aperture, ISO) are manually overridden", the controller "must rely on extra metadata" — [PPISP](https://arxiv.org/html/2601.18336).
- Ablation (Tanks & Temples, novel-view PSNR): full 24.62; no exposure module 23.33; no vignetting 24.08; no colour correction 24.27; no CRF 24.36 — [PPISP](https://arxiv.org/html/2601.18336).
- The PPISP-Auto data are stills from ±2 EV brackets, re-developed "with normalized, automatic exposure compensation and white balancing". They are not video. With 3DGS, the controller gives 22.86 vs vanilla 22.29 PSNR, against a PSNR-CC of 23.17 — [PPISP](https://arxiv.org/html/2601.18336).
- PPISP is available as `post_processing="ppisp"` in gsplat's trainer [code] — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py). The authors' code is reported at github.com/nv-tlabs/ppisp (search summary of the project page, not opened) — [PPISP project page](https://research.nvidia.com/labs/sil/projects/ppisp).

**Metadata**
- With exposure metadata concatenated to the controller, HDR-NeRF-data PSNR rises from 17.86 to 34.30; ADOP with metadata-initialised exposure rises from 15.49 to 31.27. The table alignment caveat from §2 applies — [PPISP](https://arxiv.org/html/2601.18336).
- HDR-NeRF renders held-out views at the given exposure time Δt. NeRF-W, by contrast, "controls the appearance of rendered views by linearly interpolating their learned appearance vectors" and so cannot render a specified novel exposure time — [HDR-NeRF](https://ar5iv.labs.arxiv.org/html/2111.14451).
- Block-NeRF conditions appearance on shutter speed × analog gain. Removing it costs only 0.05 dB under P1 (23.60 vs 23.55), where per-image codes are fitted to the test image anyway — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263).

**Neighbours in time or space**
- Driving (arXiv 2506.05280): for held-out frames the method "first conducts a temporal proximity search to identify the most relevant grids", then performs "scale-specific interpolation using the two nearest grids found". The overall method gains +0.15 (Waymo) to +0.90 (NuScenes) dB novel-view PSNR over the "Baseline". The interpolation step is not ablated separately — [arXiv 2506.05280](https://arxiv.org/html/2506.05280v2).
- HUGSIM maps each camera's extrinsics through a small MLP to an exposure affine (3×3 A, 3×1 b), "inspired by Urban Radiance Field". The paper gives +0.34 dB on KITTI-360 and does not state how held-out frames are handled; since the input is the pose, the transform appears to need no test pixels — [HUGSIM](https://arxiv.org/html/2412.01718).
- DyNeRF renders in-between times by "interpolating sub-frame latent codes between two discrete time-dependent latent codes". This gives "a smooth and plausible representation of dynamics", but it is shown only qualitatively. The paper notes that inconsistent camera colour gets absorbed into view-dependent effects and that "learning color calibration may address this problem" — [DyNeRF](https://ar5iv.labs.arxiv.org/html/2103.02597).
- NeRF-W: interpolating between two training embeddings "smoothly transitions between the two end points" without geometry artifacts. This is used only for visualisation — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268).
- Block-NeRF picks appearance for a neighbouring block without GT. It "freeze[s] the Block-NeRF network weights and only optimize[s] the appearance code of the target" to match the adjacent block's rendering in jointly visible regions, which converges in about 100 iterations, and then propagates outward — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263).
- Auto-exposure SLAM pointers, not read in full:
  - AERGS-SLAM (CVPR 2026) models a learned camera response / "camera exposure network" (snippet; PDF returned 403) — [AERGS-SLAM](https://openaccess.thecvf.com/content/CVPR2026/papers/Zhou_AERGS-SLAM_Auto-Exposure-Robust_Stereo_3D_Gaussian_Splatting_SLAM_CVPR_2026_paper.pdf).
  - Deblur-GS-SLAM learns two exposure parameters by rendering each keyframe's previous and next frames (snippet) — [Deblur GS-SLAM](https://arxiv.org/pdf/2503.12572).
  - GauS-SLAM uses per-frame compensation coefficients a, b (snippet) — [GauS-SLAM](https://arxiv.org/pdf/2505.01934).

### Inferences
- **Why time interpolation helps on real data and fails on injected noise.** A camera's auto exposure is a feedback controller reacting to scene brightness, so consecutive frames' gains are strongly correlated and interpolation predicts them well. This is consistent with the project's +0.2–0.4 dB on clean data. Injected i.i.d. gains carry no temporal correlation.
  - With noise variance σ² per frame, a two-neighbour average still carries σ²/2 of injected variance into the prediction. If the scored GT is clean, that whole term is error. If the scored GT carried its own independent draw, the error variance would be 1.5σ², against σ² for the mean.
  - Averaging K neighbours shrinks the injected part to σ²/K and converges to the mean, which equals neutral under a zero-mean gauge. That matches "smoothed ≈ neutral".
  - Under i.i.d. noise, the mean is the minimum-squared-error GT-free guess. No pixel-free predictor can do better unless metadata exists, as PPISP's HDR-NeRF results show for bracketing.
- **A PPISP-style controller is the principled GT-free predictor for real auto exposure.** It conditions on rendered scene content, which is what an AE loop responds to. It should not be able to predict injected i.i.d. gains, and on such data it should, like smoothing, fall back to approximately the mean.
- **Best GT-free option for TUM.** A hybrid is plausible: temporal smoothing of training-frame gains, plus a content-based correction. Whether it beats plain time interpolation is untested. As far as I know TUM RGB-D provides no per-frame exposure metadata (not verified), which rules out the metadata route that dominates in HDR-NeRF.

### Gaps
- I found no published quantitative evaluation of predicting a held-out frame's exposure or appearance by interpolating neighbouring training frames in an auto-exposure video. This includes HyperNeRF and Nerfies code-level handling, which was not verified. The driving paper does not ablate its temporal-proximity interpolation.
- PPISP evaluates stills, not video, and its "auto" set is re-developed from brackets. No video AE dataset was evaluated.
- The AERGS-SLAM, Deblur-GS-SLAM and GauS-SLAM evaluation protocols were not read: the PDF was blocked or only snippets were seen.

---

## 5. How can a strict neutral score and an appearance-matched score be reported side by side?

### Takeaway
There is solid precedent for reporting both, with explicit labels:
- PPISP: PSNR is primary and GT-free; PSNR-CC sits in an adjacent column and is called out as GT-dependent.
- BilaRF: sRGB and CC PSNR side by side.
- multinerf: writes plain and `cc` metric files for every image.
- gsplat and nerfstudio splatfacto: compute `cc_*` beside the plain metrics when enabled.
- NerfBaselines: P1 official, P2 in a separate comparison with rank changes shown.
- 3DGS: labels `--train_test_exp` metrics as non-comparable.
- Nerfstudio paper: uses separate tables per protocol.

For the project: keep **neutral** as the primary score. Add a GT-free "time-interpolated gain" column. Add an oracle CC column as a labelled diagnostic upper bound, all on the same renders.

### Cited Findings
- PPISP reports PSNR, PSNR-CC, SSIM and LPIPS for every row. It argues that the GT-free PSNR is the realistic one and that PSNR-CC "masks the differences between the methods" — [PPISP](https://arxiv.org/html/2601.18336).
- BilaRF reports "sRGB" PSNR alongside "Affine-aligned sRGB" PSNR, SSIM and LPIPS, in the main table and per scene in the appendix — [BilaRF](https://arxiv.org/html/2406.00448).
- multinerf logs `eval_metrics_cc/` scalars and per-image histograms next to the plain metrics. It writes `metric_cc_{name}_{step}.txt` files alongside the plain metric files [code] — [multinerf eval.py](https://raw.githubusercontent.com/google-research/multinerf/main/eval.py).
- gsplat (`use_color_correction_metric`, affine or quadratic) and nerfstudio 1.1.5 splatfacto (`color_corrected_metrics`) add `cc_psnr`, `cc_ssim` and `cc_lpips` to the plain metrics [code] — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py), [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py).
- NerfBaselines keeps P1 as official and shows P2 results in a separate table with the resulting ranks — [NerfBaselines](https://arxiv.org/html/2406.17345).
- 3DGS states that `--train_test_exp` metrics "are not comparable to those from models trained without it" — [3DGS results.md](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/results.md).
- The nerfstudio paper uses a protocol without TTO for its Mip-NeRF 360 comparison (Table 1) and a TTO protocol for its ablation (Table 2), stating the difference explicitly — [Nerfstudio paper](https://ar5iv.labs.arxiv.org/html/2302.04264).
- Splat-SLAM spells out the protocol change it applied to a baseline (MonoGS) to make the comparison fair — [Splat-SLAM](https://arxiv.org/html/2405.16544).

### Inferences
- **Suggested table layout for the report, all computed on the same checkpoints and renders, with a short column note on what information each uses:**
  1. **Neutral (primary, strict, no held-out information).** Per-image gains at zero, or at the mean under a zero-mean gauge; the report must say which.
  2. **GT-free predicted (supplementary).** Gain interpolated from neighbouring training frames in time, labelled "uses held-out frame index/time, no pixels". Optionally add a smoothed variant.
  3. **Oracle CC (diagnostic, uses GT).** Per-channel affine (6 parameters per image) fitted to the scored image. Report the fit type, since multinerf's default is a quadratic cross-channel polynomial and gsplat's is affine.
  4. Optionally **P1** (gain fitted on the left half, scored on the right), for comparability with Photo Tourism-style papers.
- **Report the gaps, not only the levels.** "Oracle CC − neutral" measures how much of the error is appearance mismatch. "Predicted − neutral" measures how much of that a GT-free predictor recovers. On injected exposure noise, the predicted column will show the expected collapse of interpolation (~17–18 dB) and the reversion of smoothing to neutral; this is a result in itself and should be explained, not hidden.
- **Guardrails.**
  - Never select methods, seeds or thresholds on CC or P1 numbers.
  - Freeze the CC implementation before scoring.
  - Compute CC on the same masked or valid pixels as the primary metric.
  - Note that CC can be slightly *below* plain PSNR (e.g. PPISP Table 1: 3DGS on Mip-NeRF 360, 27.67 vs 27.54), because the alignment is not a pure MSE fit on all pixels: multinerf excludes clipped pixels.
  - Run all paired comparisons with the same seed pairing as the primary metric.
- **Framing for a course report.** "Under the project's strict protocol the per-image gain model costs 1.6 dB on clean data. This is the same phenomenon reported by nerfstudio (+1.66 dB when appearance embeddings are removed) and PPISP (per-frame BilaRF/ADOP below vanilla by 1–3 dB on novel views). Appearance-matched and oracle scores are reported as supplementary columns so that the strict score's interpretation is transparent."

### Gaps
- I did not verify whether nerfstudio 1.1.5's `ns-eval` writes the `cc_*` metrics into its output JSON when `color_corrected_metrics=True`. The model code returns them, so it probably does.
- No source reports a formal statistical protocol (paired tests, confidence intervals) for comparing neutral and appearance-matched scores. The project's existing paired-seed rules from its decision log would have to serve.
