# Training-time pixel masking and uncertainty weighting of the photometric loss in NeRF / 3DGS

These notes support a decision on a per-image "trust region" for splatfacto (nerfstudio v1.1.5, gsplat 1.4.0) on TUM fr1/desk and fr3/long_office_household with corrupted poses. Status tags: **[PR]** means a fetched page shows a peer-reviewed venue. **[PR?]** means I believe the paper is peer-reviewed, but no fetched page showed the venue. **[preprint]** means arXiv only, as far as the fetched page shows. All numbers are PSNR in dB, SSIM and LPIPS unless stated otherwise.

## Q1. Which methods mask or down-weight pixels during NeRF/3DGS training? How is the mask computed, when does it switch on, is it soft or hard, does it gate densification, and what does it target?

### Takeaway
Pixel masking during radiance-field training is a mature, well-benchmarked idea, but every method found was built for **transient distractors** (and sometimes lighting) under **given COLMAP poses**, not for pose error. Successful 3DGS recipes share four traits:
- a **hard (binarised) mask**;
- a **warm-up** of 500–2,000+ steps (or a ramp) before the mask acts;
- a mask signal that is either **decoupled from the map gradients** (a detached predictor on frozen DINOv2/Stable-Diffusion features) or **precomputed**;
- **explicit changes to adaptive density control (ADC) and opacity reset**.

### Cited Findings

#### Overview (details and sources in the bullets below)
| Method | Status | Mask / weight source | When it acts | Soft / hard | ADC / opacity-reset interplay | Target |
|---|---|---|---|---|---|---|
| NeRF-W | [PR?] | transient head renders per-ray variance β | from start | soft | n/a (NeRF) | transients + appearance |
| RobustNeRF | [PR?] | previous-iteration residuals, median trim, spatial smoothing | online from start | hard | n/a | distractors |
| NeRF On-the-go | [PR?] | DINOv2 → MLP β, SSIM-based loss, detached | online, no warm-up described | soft | n/a | distractors |
| NeRF-HuGS | [PR?] | SIFT match frequency + residual of a 5k-iter Nerfacto + SAM | precomputed | hard | n/a | distractors |
| SpotLessSplats | [PR] TOG 2025 | residual trim + Stable Diffusion features (clustering or MLP) | annealed Bernoulli blend | hard (sampled) | opacity reset disabled; utilization-based pruning | distractors |
| WildGaussians | [PR] NeurIPS 2024 | DINOv2 cosine-sim → per-image affine + softplus σ | after 2k steps; paused after opacity resets | hard | binarised to avoid over-densification | occluders (+ separate appearance model) |
| Splatfacto-W | [preprint] | residual percentile tied to current L1; 5×5 blur | online | hard | standard | transients |
| T-3DGS | [preprint] | DINOv2/FeatUp + DSSIM → uncertainty net; SAM/SAM2 propagation | after 500 iters; paused after resets | hard, dilated | not discussed | (semi-)transients in video |
| RobustSplat | [PR] ICCV 2025 | DINOv2 → MLP, residual + cosine supervision, low→high res | low-res before 10k, high-res after | soft | densification delayed to 10k, opacity reset from 15k | transients |
| DeSplat | [PR?] | no mask; per-view distractor Gaussians | from start | implicit (α) | per-view ADC; no opacity reset for distractors | distractors |
| HybridGS | [PR] CVPR 2025 | alpha of per-image 2D Gaussians | after 1k-step 3DGS warm-up | soft, binarised at 0.1 | frustum co-visibility gating | transients |
| RefineSplat | [preprint] 2026 | Grounded-SAM instances + DINOv2 entropy, adaptive threshold | every iteration | hard | entropy gradient replaces photometric densification gradient | ambiguous distractors |
| WildGS-SLAM | [PR] CVPR 2025 | DINOv2 → MLP β (SSIM + metric-depth loss) | online; off for first 12 keyframes in tracking | soft (1/β²) | – | dynamic objects (SLAM) |
| UP-NeRF | [PR] NeurIPS 2023 | separate 2D TransientNet; NeRF-W-style uncertainty ramped in | ramp between 10% and 50% of training | soft | n/a | transients during pose-free training |

#### A. Online residual / robust-statistics masks
- **RobustNeRF [PR?]** treats distractors as outliers in an IRLS / trimmed-least-squares estimator.
  - Pixels are labelled inlier if their residual from the previous iteration is below the **median (50th percentile)**.
  - The labels are smoothed with a **3×3 box kernel** (threshold 0.5), then voted over a **16×16 neighbourhood** to label 8×8 patches (threshold 0.6).
  - The weights are **binary**.
  - It runs in the MultiNeRF (mip-NeRF 360) codebase for 250k steps with batches of 64 patches. The only warm-up is a 512-step learning-rate warm-up; the paper gives no schedule for the trimming threshold. — [RobustNeRF, arXiv 2302.00833](https://arxiv.org/html/2302.00833v1)
- **Splatfacto-W [preprint]** computes its "robust mask" from per-pixel residuals.
  - The threshold is the (1−k)% percentile, with k interpolated between Per_min and Per_max according to where the current L1 sits between L1_min and L1_max.
  - A pixel is an inlier if its loss ≤ T_ε, or if it lies in the top 40% of rows (r_y ≤ 0.4H, "typically … the sky").
  - Labels are blurred with a **5×5 box kernel** and thresholded at **0.4**, giving a hard mask.
  - ADC is the standard gradient/opacity scheme. — [Splatfacto-W, arXiv 2407.12306](https://arxiv.org/html/2407.12306v2)
- **SpotLessSplats "RobustFilter" ablation** is a residual-only trim (no semantics) inside 3DGS. It is used as the baseline to show what features add. — [SpotLessSplats code README](https://github.com/lilygoli/SpotLessSplats); [paper](https://arxiv.org/html/2406.20055v2)

#### B. Learned masks / uncertainty on frozen foundation-model features (online)
- **NeRF On-the-go [PR?]**
  - **Predictor:** DINOv2 features, nearest-neighbour upsampled, feed a shallow MLP that predicts per-ray β.
  - **Uncertainty loss:** L_uncer = L_SSIM/(2β²) + λ₁·log β with λ₁ = 100, where L_SSIM = (1−L)(1−C)(1−S) on a 5×5 window. It uses SSIM rather than colour residuals because ℓ2 "struggles particularly when the color of distractors and background is close" ("cloud artifacts").
  - **Regulariser:** penalises the variance of β among rays whose features have cosine similarity above η.
  - **Sampling:** dilated patches of 32×32 with dilation 4.
  - **Weighting and decoupling:** soft weighting by β², with gradients detached between the uncertainty MLP and the NeRF. The paper contrasts this with RobustNeRF's "hard-thresholding". — [NeRF On-the-go, arXiv 2405.18715](https://arxiv.org/html/2405.18715)
- **WildGaussians [PR, NeurIPS 2024]**
  - **Predictor:** DINOv2 ViT-S/14, on images resized to a max side of 350, followed by "a trainable affine mapping … followed by softplus". The output is bilinearly upsampled and clipped to [0.1, ∞).
  - **Uncertainty loss:** L_dino = min(1, 2 − 2·cos(D̃, D)) and L_unc = L_dino/(2σ²) + λ_prior·log σ. This loss trains only the predictor.
  - **Rendering loss:** a binary mask M = 1(1/(2σ²) > 1) multiplies **both the D-SSIM and the L1** terms.
  - **Schedule:** on NeRF On-the-go there is no masking for the first **2,000** steps, and the predictor is paused for **500 steps after each opacity reset** (resets every 3,000 steps). On Photo Tourism there is no masking for 35k of 200k steps, then a 5k-step linear ramp, and a 1,500-step pause after each reset.
  - **Why binary:** direct weighting made absolute gradients too large and drove "excessive densification".
  - **Appearance** is handled separately: a per-image (32-d) and per-Gaussian (24-d) embedding feed an MLP that outputs a per-channel affine colour transform. — [WildGaussians, arXiv 2407.08447](https://arxiv.org/html/2407.08447); venue in [arXiv abstract](https://arxiv.org/abs/2407.08447)
- **SpotLessSplats (SLS) [PR, ACM TOG 2025]**
  - **Features:** Stable Diffusion v2.1, 2nd upsampling layer, timestep 261, empty prompt, **precomputed once**.
  - **Residual trim:** residuals are thresholded at a generalized-median ρ (percentile τ = 0.5), estimated from a discounted histogram across batches (bucket width 10⁻³). The result is dilated (3×3 box, threshold 0.5).
  - **SLS-agg:** agglomerative clustering into C = 100 clusters per image. A cluster is an inlier if more than 50% of its pixels are inliers.
  - **SLS-mlp:** a 1×1-conv MLP on features plus degree-20 positional encoding, supervised by residual masks at τ = 0.5 and τ = 0.9, with a Lipschitz regulariser (λ = 0.5). It is optimised alternately with 3DGS.
  - **Mask schedule:** each pixel is sampled from Bernoulli(α·1 + (1−α)·M*), with α decaying as a staircase exponential. The reported values are β₁ = 3×10⁻⁴ and β₂ = 1.5, and β₁ is set 10× higher for the three most occluded On-the-go scenes.
  - **Loss:** the paper describes a **masked L1 only**.
  - **ADC changes:**
    - **Opacity reset is disabled** because it "interferes with residual distribution tracking". Instead, at step 8,000 the non-diffuse SH coefficients are reset to 0.001.
    - **Utilization-based pruning (UBP)** is added: a splat is pruned when the masked norm of the derivative of rendered colour w.r.t. its projected position (computed every 100 steps over 100 images, steps 500–15k) is below κ = 10⁻⁸. — [SpotLessSplats, arXiv 2406.20055](https://arxiv.org/html/2406.20055v2); venue on [project page / listing](https://spotlesssplats.github.io)
- **T-3DGS [preprint]**
  - **Signal:** a residual of DINOv2 cosine distance (upsampled with FeatUp) plus DSSIM, fed to an uncertainty network (RUP) trained with an NLL objective. Masks are detached when updating the Gaussians.
  - **Schedule:** RUP starts after **500** 3DGS iterations and is paused for **250** iterations after every opacity reset.
  - **Binary mask:** set where the KL divergence exceeds a threshold C. It is refined by SAM (≤10 point prompts per component) and **propagated through the video with SAM2** (forward/backward/forward passes, 10-frame memory).
  - **Loss:** the mask is dilated by 10 px and applied as a Hadamard product to both SSIM and L1. — [T-3DGS, arXiv 2412.00155](https://arxiv.org/html/2412.00155v2)
- **RobustSplat [PR, ICCV 2025]**
  - **Predictor:** DINOv2 ViT-S/14 features feed a 2-layer MLP with a sigmoid output, giving a **soft** mask.
  - **Supervision:** a residual loss (τ_u = 0.6, τ_l = 0.8, following SLS) and a cosine loss toward max(2·cos − 1, 0).
  - **Early regulariser:** e^(−i/2000)·‖1 − M‖ with λ = 2 pushes **early masks toward "static"**.
  - **Scale cascade:** low resolution (224×224 features) before densification starts, high resolution (504×504) afterwards. Masks are dilated with kernel 7. — [RobustSplat, arXiv 2506.02751](https://arxiv.org/html/2506.02751v3); [ICCV 2025 poster](https://iccv.thecvf.com/virtual/2025/poster/1114)
- **RefineSplat [preprint, 2026]**
  - **Local mask:** Grounded-SAM instances are combined with per-pixel entropy from a frozen 2-layer MLP on DINOv2. An adaptive per-iteration threshold maximises a Shannon-entropy split.
  - **Global mask:** feature cosine-similarity uncertainty divided by entropy, then box-filtered.
  - **Final mask:** the union of the two, hard.
  - **Densification:** the photometric positional gradient is **replaced by an entropy-based gradient**, and Gaussians are merged when the colour residual is < 0.15 and the overlap is > 0.3. — [RefineSplat, arXiv 2606.29496](https://arxiv.org/html/2606.29496)
- **Asymmetric Dual 3DGS (AsymGS) [PR, NeurIPS 2025 Spotlight]** trains two 3DGS models in parallel with a consistency constraint. They use **complementary masks** (a multi-cue adaptive mask and a self-supervised soft mask), explicitly so they do not collapse into shared failure modes through **confirmation bias**. A lighter variant replaces one model with an EMA proxy. — [AsymGS, arXiv 2506.03538](https://arxiv.org/abs/2506.03538)
- **Robust3DGS (Ungermann et al.) [PR, GCPR 2024]** combines image-residual analysis with a pretrained segmentation network, and ignores the resulting segments in the loss. It reports **+1.86 dB** over 3DGS. — [arXiv 2408.11697](https://arxiv.org/abs/2408.11697)
- **WildGS-SLAM [PR, CVPR 2025]** (monocular SLAM)
  - **Predictor:** a shallow MLP on (3D-aware fine-tuned) DINOv2 features predicts β.
  - **Training loss:** (SSIM′ + λ₁·depth-L1 vs Metric3D v2)/β² plus variance and log β regularisers. It is trained online, with gradients detached from the map.
  - **Tracking:** β weights the DBA reprojection terms (Σ/β²), but **disabled for the first 12 keyframes** because the MLP is untrained.
  - **Mapping:** loss (λ₅·L_color + λ₆·L_depth)/β², a soft weight. The uncertainty map is **downsampled to 1/3 resolution** for mapping. — [WildGS-SLAM, arXiv 2504.03886](https://arxiv.org/html/2504.03886v1); [CVPR 2025 poster](https://cvpr.thecvf.com/virtual/2025/poster/34662)

#### C. Masks precomputed before training from input-only cues
- **NeRF-HuGS [PR?]** builds masks before training and uses them as fixed binary per-pixel loss weights.
  - **SfM cue:** for each COLMAP SIFT feature, the number of images it is matched in is normalised and thresholded (T_SfM = 0.2 on Kubric, 0.01 on the Distractor/RobustNeRF and Phototourism data). Surviving points are used as SAM prompts.
  - **Residual cue:** the residual of a Nerfacto model trained for about **5k iterations**, keeping pixels below a high quantile (T_CR = 0.9 / 0.95 / 0.97).
  - **Fusion:** SAM runs a 64×64 point grid, and instances that overlap the heuristic map by at least 50% are kept.
  - **Rationale for two cues:** textureless static regions get few SfM features, so the residual cue is needed. — [NeRF-HuGS, arXiv 2403.17537](https://arxiv.org/html/2403.17537)
- **nerfstudio native masks:** a per-frame `mask_path` in transforms.json ("Black corresponds to regions to ignore") lets you mask out "moving objects such as people". "If used, all images must have a mask", and the docs warn that "the current implementation of masking is inefficient and will cause large memory allocations". — [nerfstudio data conventions](https://docs.nerf.studio/quickstart/data_conventions.html)

#### D. No explicit mask: explicit transient components absorb inconsistency
- **NeRF-W [PR?]**
  - A transient head adds transient density and colour, and renders a per-ray variance β.
  - Loss: ‖C − Ĉ‖²/(2β²) + log(β²)/2 + (λ_u/K)·Σσ^(τ), with λ_u = 0.01 and β_min = 0.03.
  - Appearance embeddings are 48-d. At test time, appearance is fitted on the left half of each test image and metrics are computed on the right half. — [NeRF-W (ar5iv 2008.02268)](https://ar5iv.labs.arxiv.org/html/2008.02268)
- **GS-W [PR?]** gives each Gaussian separate intrinsic and dynamic appearance features, and reduces transient occluders with "a 2D visibility map". — [GS-W, arXiv 2403.15704](https://arxiv.org/abs/2403.15704)
- **DeSplat [PR?]**
  - **Representation:** static Gaussians come from SfM, plus **per-view distractor Gaussians**: 1,000 per image, initialised on a plane at depth 0.02 in front of each camera, and composited as c_d + (1 − α_d)·c_s.
  - **Regularisers:** 0.01·|1 − α_s| + 0.01·|α_d|.
  - **ADC:** distractor ADC runs per view after the image has been trained 10 times, and **opacity reset is disabled for distractors**.
  - The baseline is nerfstudio's Splatfacto. — [DeSplat, arXiv 2411.19756](https://arxiv.org/html/2411.19756)
- **HybridGS [PR, CVPR 2025]**
  - **Representation:** per-image 2D Gaussians model transients; 3D Gaussians model statics.
  - **Schedule:**
    - a 1k-step 3DGS-only warm-up (for a 100-image scene);
    - alternating stages (2DGS 10k / 3DGS 1k steps);
    - a 30k-step joint fine-tune.
  - **Mask:** the transient mask is the accumulated alpha of the 2D Gaussians, binarised at 0.1 when optimising the 3DGS.
  - **Co-visibility gating:** "multi-view regulated supervision" updates only the 3D Gaussians inside the intersection of the frustums of K = 4 sampled views. — [HybridGS, arXiv 2412.03844](https://arxiv.org/html/2412.03844); venue in [abstract](https://arxiv.org/abs/2412.03844)
- **UP-NeRF [PR, NeurIPS 2023]** models transients with a **separate 2D TransientNet on deep features**, "so their gradients do not flow into the pose parameters". Its NeRF-W-style uncertainty weight is **zero early and ramps to one between 10% and 50% of training**. — [UP-NeRF, arXiv 2311.03784](https://arxiv.org/html/2311.03784); [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2023/file/d705dd6e77decdc399162d6d5b92f6e8-Paper-Conference.pdf)

#### E. Uncertainty or reliability signals that are not transient masks
- **Bayes' Rays [PR?]** is **post-hoc**: it builds a volumetric uncertainty field for a pre-trained NeRF from spatial perturbations and a Laplace approximation, "without modifying the training process". — [arXiv 2309.03185](https://arxiv.org/abs/2309.03185)
  - Its code performs clean-up by thresholding the uncertainty (`--filter-out True --filter-thresh`). It supports only Nerfacto, instant-NGP and Mip-NeRF. — [BayesRays GitHub](https://github.com/BayesRays/BayesRays)
- **FisherRF [PR?]** uses Fisher information on radiance-field parameters for view selection, active mapping and uncertainty quantification. It is not a training-loss mask. — [arXiv 2311.17874](https://arxiv.org/abs/2311.17874)
- **TrustGS [preprint, Dec 2026]** derives per-pixel uncertainty from the variance of colour under the alpha-compositing weights, with a single forward pass and no extra head. It calibrates this with a **stop-gradient** heteroscedastic NLL "meant to stop the model from raising uncertainty to avoid hard pixels". It reports that heuristic image-trust weighting hurt held-out results in an ablation and was dropped. The tests use Deblur-NeRF blur scenes. — [TrustGS, arXiv 2612.03164](https://arxiv.org/abs/2612.03164) (abstract-level only)
- **VarSplat [PR, CVPR 2026]** learns a per-splat appearance variance and renders a per-pixel uncertainty map (law of total variance). It uses the map to focus RGB-D SLAM tracking, submap registration and loop detection on reliable regions. It is evaluated on Replica, TUM RGB-D, ScanNet and ScanNet++. — [VarSplat, arXiv 2603.09673](https://arxiv.org/abs/2603.09673)
- **SplaTAM [PR?]** renders a silhouette (accumulated opacity).
  - **Tracking:** the loss uses only pixels with S > 0.99 ("well-optimized parts of the map").
  - **Densification:** where S < 0.5, or where the depth error exceeds 50× the median.
  - **Mapping:** "we don't use the silhouette mask as we want to optimize over all pixels". — [SplaTAM, arXiv 2312.02126](https://arxiv.org/html/2312.02126)
- **PCM-NeRF [PR, CVPR-W 2026]** works at the **camera level**, not the pixel level. Each pose has a learnable variance, initialised from SfM correspondence quality, and "uncertain cameras receive damped gradient updates". — [PCM-NeRF, arXiv 2604.17831](https://arxiv.org/abs/2604.17831)
- **Robust Gaussian Splatting (Darmon et al.) [preprint]** has **no per-pixel mask**. It models motion blur "as a Gaussian distribution over camera poses", treats pose error as a special case of it, and adds defocus and a per-image affine colour transform. Poses are jointly optimised. — [arXiv 2404.04211](https://arxiv.org/html/2404.04211)

#### F. How the project's own stack treats a mask (nerfstudio v1.1.5 / gsplat 1.4.0)
- **splatfacto v1.1.5:**
  - If `"mask"` is in the batch, it sets the "masked part of both ground-truth and rendered image to black", with the comment "**This is a little bit sketchy for the SSIM loss**".
  - The loss is (1 − 0.2)·L1.mean() + 0.2·(1 − SSIM), computed on the masked images.
  - Densification is delegated to gsplat's `DefaultStrategy` with `absgrad`. Defaults: `densify_grad_thresh` 0.0008, `refine_every` 100, `warmup_length` 500, `stop_split_at` 15000, `reset_alpha_every` 30, `cull_alpha_thresh` 0.1.
  - The camera optimiser is off by default; when on, it is applied to the training cameras only. — [splatfacto.py @ v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- **gsplat 1.4.0 `DefaultStrategy`:**
  - `count` is incremented for every Gaussian with `radii > 0`, regardless of its gradient.
  - Growth uses `grad2d / count > grow_grad2d`.
  - Opacity is reset every `reset_every` steps to `prune_opa * 2`. — [gsplat default.py @ v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/gsplat/strategy/default.py)

### Inferences
- **The four families map onto the three timing options in the project's open question:**
  - "**Before pose correction**" means a precomputed, map-independent mask (family C, NeRF-HuGS style).
  - "**After pose correction**" means an online residual or feature mask with frozen corrected cameras (families A/B). Every method in A/B was validated in exactly this setting: fixed COLMAP poses.
  - "**Jointly**" has only two worked examples: UP-NeRF (delayed ramp, transient gradients isolated from poses) and WildGS-SLAM (uncertainty off for the first 12 keyframes, detached predictor).
- **A static per-image mask needs no new code in splatfacto v1.1.5:** it can go through `mask_path`. Read from the code (not tested), this has four side effects:
  1. Zeroing both images means SSIM windows that straddle the mask border see an artificial black edge in both images.
  2. `.mean()` over all pixels shrinks the effective loss weight as the masked fraction grows.
  3. Gaussians seen mostly through masked pixels collect +1 count but zero gradient, so their average gradient is diluted and they densify less.
  4. Gaussians supervised only by masked pixels get no gradient after an opacity reset (every 3,000 steps), so they can stay near-transparent. This would produce holes in test views that see that content. It is consistent with SLS disabling opacity reset and with WildGaussians/T-3DGS pausing their mask predictor after resets.
- **If NF (camera optimiser on) is combined with the mask, the pose gradient comes only from unmasked pixels**, because the same masked loss drives both map and poses. This follows from the v1.1.5 loss code.

### Gaps
- I did not verify whether upstream gsplat ships a SpotLessSplats example. The official SLS code is a **fork** of gsplat.
- Exact SSIM handling inside the official SLS code was not checked: the paper only describes masked L1.
- No fetched page confirmed peer-review venues for NeRF-W, RobustNeRF, NeRF On-the-go, NeRF-HuGS, GS-W, DeSplat, Bayes' Rays, FisherRF or SplaTAM. They are marked [PR?].
- AsymGS's mask formulas and numbers were not extracted: only the abstract page was read.
- HybridGS and T-3DGS do not discuss how their masks affect densification statistics.

## Q2. What quantitative gains and costs are reported, on which datasets? Are there results on indoor RGB-D (TUM RGB-D, ScanNet, Replica)?

### Takeaway
On distractor benchmarks, masking gives about **+2 to +4 dB over vanilla 3DGS**. These are the RobustNeRF dataset (indoor tabletop captures) and NeRF On-the-go (casual captures, mostly outdoor). The extra training time runs from about 1.1× to 3.5×. Most of the "in-the-wild" gain on photo collections comes from **appearance modelling, not masking**. Evidence on clean data is thin and slightly negative. There are **no reported results for trust masks on TUM fr1/desk or fr3/long_office_household mapping quality**, and none with injected pose noise. The indoor RGB-D evidence is SLAM-style: WildGS-SLAM, SplaTAM and VarSplat on TUM, plus Robust GS on ScanNet++, which uses no mask.

### Cited Findings
- **RobustNeRF vs mip-NeRF 360** (distractor scenes):
  - Statue 20.89 vs 19.64; Android 21.72 vs 19.53; Crab 30.75 vs 27.72; BabyYoda 30.87 vs 25.22.
  - Clean-trained mip-NeRF 360 reaches 23.57 / 23.10 / 32.55 / 32.63.
  - On distraction-free data RobustNeRF "mildly under-performs mip-NeRF 360" in quality and training time. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
- **NeRF On-the-go vs RobustNeRF** on the On-the-go dataset:
  - PSNR: Mountain 20.15 vs 17.54; Fountain 20.11 vs 15.65; Corner 24.22 vs 23.04; Patio 20.78 vs 20.39; Spot 23.33 vs 20.65; Patio-High 21.41 vs 20.54.
  - Cost: 250k iterations take about 12 h on 4× RTX 4090. — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
- **SpotLessSplats:**
  - Average over RobustNeRF + On-the-go scenes: 3DGS 22.60, RobustFilter 24.85, SLS-agg 26.08, SLS-mlp without UBP 26.11, SLS-mlp with UBP 25.77.
  - Per scene, e.g. Android 25.15 vs 3DGS 23.33; Yoda 33.60 vs 27.15; Spot 25.76 vs 20.72; Patio 22.24 vs 18.25.
  - UBP gives 4–6× fewer Gaussians, about 2× faster training and 3× faster inference. On clean MipNeRF360 it gives 2–4.5× fewer Gaussians; clean-data quality numbers were not in the text I read. — [SpotLessSplats](https://arxiv.org/html/2406.20055v2)
- **WildGaussians:**
  - On-the-go average: 22.15 / 0.756 / 0.167, vs 3DGS 19.30 / 0.669 / 0.253 and NeRF On-the-go 21.71 / 0.731 / 0.163.
  - Cost: 0.50 GPU-h and 108 FPS, vs 0.35 h and 116 FPS for 3DGS (RTX 4090). Photo Tourism takes 7.2 GPU-h. — [WildGaussians](https://arxiv.org/html/2407.08447)
- **RobustSplat:**
  - On-the-go mean: 23.22 / 0.818 / 0.149, vs T-3DGS 22.87, WildGaussians 22.45, Robust3DGS 22.45, SLS 22.17 and 3DGS 19.09.
  - RobustNeRF-dataset mean: 29.36, vs SLS 28.58, T-3DGS 28.25 and 3DGS 26.21.
  - Training time (RTX 3090, Mountain): 3DGS 12.21 min; RobustSplat 15.43 min; SLS 13.48 min + 6.9 min of SD feature extraction; WildGaussians 32.63 min. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
- **T-3DGS:**
  - On-the-go mean: 23.17 / 0.82 / 0.16, vs SLS 22.46 and WildGaussians 22.64.
  - On the authors' **five densely captured indoor video scenes**: 28.08 with temporal mask refinement vs 25.71 without, SLS 24.86 and WildGaussians 24.92.
  - RobustNeRF dataset: 29.71 vs SLS 29.85. The authors say this dataset is not "sufficiently challenging" to separate methods.
  - Runtime is not reported. — [T-3DGS](https://arxiv.org/html/2412.00155v2)
- **HybridGS:**
  - The paper claims **+1.10 dB** over SLS-mlp on On-the-go. Averaging Table 1 per scene gives about 22.66 vs 21.57 (my extraction's arithmetic).
  - RobustNeRF dataset: about 29.93 vs 29.28.
  - Cost: about 0.18 GPU-h per 100-image scene on an RTX 4090. On Corner it uses 2.20 GB vs 3.21 GB of training memory and runs at 160 vs 116 FPS compared with 3DGS. — [HybridGS](https://arxiv.org/html/2412.03844)
- **DeSplat vs SLS-mlp:**
  - It is better on Statue (23.40 vs 22.69) and Yoda (35.60 vs 33.60).
  - It is worse on Mountain (19.59 vs 22.53) and Fountain (20.27 vs 22.81).
  - Memory is only slightly above Splatfacto. — [DeSplat](https://arxiv.org/html/2411.19756)
- **NeRF-HuGS (precomputed masks)** on the Distractor (RobustNeRF) data:
  - Nerfacto 22.06 → 25.66 and Mip-NeRF 360 23.67 → 27.29, vs RobustNeRF 26.47.
  - The authors call the Phototourism gains small because transients rarely occlude test views. — [NeRF-HuGS](https://arxiv.org/html/2403.17537)
- **RefineSplat [preprint]:**
  - Average over On-the-go, Photo Tourism and Drone data: 23.51 / 0.782 / 0.189, vs WildGaussians 22.15, RobustSplat 20.93 and DroneSplat 20.44.
  - GPU time is 0.93 h vs SLS 1.87 h.
  - Its own "Ambiguous wild" set has 18 phone-captured scenes, **7 of them indoor**. — [RefineSplat](https://arxiv.org/html/2606.29496)
- **Photo collections (appearance-dominated):**
  - Splatfacto-W gets 26.87 / 22.66 / 22.53 (Brandenburg / Trevi / Sacre), vs 3DGS 19.99 / 18.47 / 17.57. It trains in 1.05 h at 40.2 FPS, vs 0.30 h at 181 FPS for 3DGS (RTX 2080Ti). — [Splatfacto-W](https://arxiv.org/html/2407.12306v2)
  - In NeRF-W's ablation, NeRF-A (appearance only) beats NeRF-U (transient/uncertainty only) on all six scenes, e.g. Brandenburg 27.96 vs 19.49. NeRF-U is even below plain NeRF there (21.05). — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
- **Indoor RGB-D, WildGS-SLAM (monocular):**
  - TUM RGB-D dynamic average ATE: **1.63 cm**, vs 1.91 without the uncertainty β.
  - Bonn: 2.31 vs 5.11.
  - **Static TUM** average: 1.1, on par with Splat-SLAM. On **fr1/desk** it gets 1.7 vs Splat-SLAM's 1.6. No uncertainty-off ablation on static data is shown.
  - Rendering on TUM is shown only qualitatively. The full pipeline runs at about 0.5 FPS. — [WildGS-SLAM](https://arxiv.org/html/2504.03886v1)
- **Indoor RGB-D, SplaTAM:** TUM ATE averages 5.48 cm, using a silhouette mask in tracking only. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **Indoor RGB-D, VarSplat:** evaluated on Replica, TUM, ScanNet and ScanNet++. The abstract gives no numbers. — [VarSplat](https://arxiv.org/abs/2603.09673)
- **Indoor, ScanNet++ smartphone video (no mask), Robust GS:**
  - 49 validation scenes: 3DGS 23.87 → 24.08.
  - Ablation: baseline 21.71 → +colour transform 23.08 → +pose optimisation 23.87 → +motion-blur model 24.08.
  - Nerfacto with image codes reaches 27.09. — [Robust GS](https://arxiv.org/html/2404.04211)
- **The same baseline varies across papers:**
  - SLS on On-the-go: 22.17 (per RobustSplat) vs 22.46 (per T-3DGS). — [RobustSplat](https://arxiv.org/html/2506.02751v3); [T-3DGS](https://arxiv.org/html/2412.00155v2)
  - GS-W on Brandenburg: 27.96 in Splatfacto-W's table vs 23.51 in WildGaussians' table. — [Splatfacto-W](https://arxiv.org/html/2407.12306v2); [WildGaussians](https://arxiv.org/html/2407.08447)

### Inferences
- **Clean data:** RobustNeRF recovers only about 32–76% of the gap to clean training on its scenes (Statue 1.25 of 3.93 dB; BabyYoda 5.65 of 7.41 dB). Discarding pixels therefore has a price. For the project's Clean condition, a trust mask is more likely to cost tenths of a dB than to gain, unless it removes something real such as motion-blurred or overexposed pixels.
- **Effect size vs this project's noise floor:** cross-paper spreads for the same baseline (≥0.3 dB) are about the size of the 0.3 dB decision threshold. Only the project's own paired seeds can decide. Published deltas are useful only as orders of magnitude.
- **fr1/desk and fr3/long_office_household are essentially static,** so the "outliers" a trust region would target are pose misregistration, blur, exposure and depth-RGB misregistration, not transients. None of the benchmarks above measures that case.
- **Compute fits a 16 GB GPU:** all 3DGS methods above ran on single 11–24 GB GPUs at 250–300 images. DINOv2 ViT-S/14 is the lightest feature option; SD v2.1 features need an extra precompute pass.

### Gaps
- No paper found reports masked-3DGS mapping quality on TUM fr1/desk or fr3/long_office_household.
- Clean-data quality for SLS, WildGaussians or RobustSplat (mask on, no distractors) was not found in the parts I read.
- VarSplat's TUM/ScanNet numbers and its mapping-loss weighting were not available from the abstract.
- VRAM of SD v2.1 feature extraction was not found.

## Q3. What failure modes are documented: confirmation bias, holes, interaction with ADC and opacity reset, threshold sensitivity, SSIM on masked images, and effects on test views that see masked content?

### Takeaway
The failure modes are well documented, and several match the project's risk directly:
- residual masks discard **fine texture and view-dependent effects** early in training (confirmation bias);
- **rarely observed regions** end up under-reconstructed or as holes;
- **densification and opacity reset** interact badly with masks, and most 3DGS methods had to change them;
- **thresholds are scene-specific**;
- **SSIM + mask** is handled inconsistently. nerfstudio's own code calls its approach "sketchy".

### Cited Findings
- **Confirmation bias / fine detail:**
  - The trimmed estimator "misclassifies fine-grained texture details early in training". PSNR is 18.21 before the spatial smoothing is added. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
  - "RobustNeRF often fails to retain fine details in low to medium-occlusion scenarios" and "tends to overlook complex structures with limited observations". — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
  - AsymGS uses two models with complementary masks specifically to avoid shared failure modes from **confirmation bias**. — [AsymGS](https://arxiv.org/abs/2506.03538)
- **View-dependent effects / non-Lambertian content flagged as unreliable:**
  - Outliers and non-Lambertian effects are ambiguous, and redescending kernels slow fine-detail learning. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
  - Uncertainty is wrong on "highly reflective surfaces". — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
  - WildGaussians cannot "capture highlights". On Trevi, water is mistaken for a transient and the uncertainty did not help. — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Highly reflective and half-static objects are classified as transient. — [NeRF-HuGS](https://arxiv.org/html/2403.17537)
  - Splatfacto-W's mask can overlook shadows and highlights, which slows convergence. — [Splatfacto-W](https://arxiv.org/html/2407.12306v2)
  - SLS removes soft shadows only partly. — [SLS](https://arxiv.org/html/2406.20055v2)
- **Holes / under-reconstruction:**
  - Regions occluded in nearly all images are hard to reconstruct. — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Aggressive UBP removes rarely viewed regions (the "vase deck" example). — [SLS](https://arxiv.org/html/2406.20055v2)
  - Distractor Gaussians capture the sky, leaving holes that lower PSNR. — [DeSplat](https://arxiv.org/html/2411.19756)
  - "Rarely-seen parts of the scene … and incorrect camera poses … can result in blur". — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
  - Discarding non-distractor pixels costs accuracy on clean data. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
- **Densification:**
  - Vanilla 3DGS densification "tends to overfit dynamic regions". Disabling it gives results comparable to SLS but loses detail where initial points are sparse, so RobustSplat delays it from step 500 to step 10k and starts opacity resets at 15k. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
  - Soft loss weights inflated gradients and caused "excessive densification", hence the binary mask. — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Photometric positional gradients "misalign Gaussians in ambiguous regions", so RefineSplat swaps in an entropy-based gradient. — [RefineSplat](https://arxiv.org/html/2606.29496)
- **Opacity reset:**
  - It "interferes with residual distribution tracking", so SLS disables it and resets SH coefficients instead. — [SLS](https://arxiv.org/html/2406.20055v2)
  - WildGaussians pauses its predictor for 500 steps after each reset; T-3DGS pauses for 250 iterations. — [WildGaussians](https://arxiv.org/html/2407.08447); [T-3DGS](https://arxiv.org/html/2412.00155v2)
  - DeSplat disables reset for its distractor Gaussians. — [DeSplat](https://arxiv.org/html/2411.19756)
- **Threshold and hyperparameter sensitivity:**
  - RobustNeRF:
    - The medium case needs an inlier fraction of at least 60%, and the hard case gets worse above 50%.
    - Keeping less than 50% of the loss slows training "significantly"; at 30% it needs about 2× the iterations. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
  - NeRF-HuGS's SfM threshold differs 20× between datasets (0.2 vs 0.01), and sensitivity sweeps span up to 0.58 dB. — [NeRF-HuGS](https://arxiv.org/html/2403.17537)
  - SLS needs a 10× larger mask-annealing rate on the three most occluded scenes. — [SLS](https://arxiv.org/html/2406.20055v2)
  - Fixed and statistical thresholds handle skewed error distributions poorly. — [RefineSplat](https://arxiv.org/html/2606.29496)
  - Patch dilation above 4 makes the uncertainty optimisation "collapse". — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
- **Resolution limits of feature-based masks:**
  - Low-resolution SD features miss thin structures and give imprecise edges. — [SLS](https://arxiv.org/html/2406.20055v2)
  - Masks are "inflated due to the low resolution", and small objects are inconsistent. — [T-3DGS](https://arxiv.org/html/2412.00155v2)
  - DINOv2 patch features are inconsistent at edges at high resolution. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
  - WildGS-SLAM maps with uncertainty at 1/3 resolution. — [WildGS-SLAM](https://arxiv.org/html/2504.03886v1)
- **Semantic and photometric ambiguity:**
  - Same-class distractors close to non-distractors lead to over-masking. — [SLS](https://arxiv.org/html/2406.20055v2)
  - Residual masks fail when distractor colour ≈ background, and semantic masks fail when distractors resemble static objects. — [RefineSplat](https://arxiv.org/html/2606.29496)
  - The ℓ2 residual fails when "the color of distractors and background is close". — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
- **Appearance changes corrupt residual masks:**
  - "Both MSE and DSSIM are not robust to appearance changes"; under strong appearance change they downweight background. — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Without illumination modelling, abrupt lighting changes produce floaters. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
- **Few observations:** distractors are hard to recognise "when a limited number of views capture the same regions". — [WildGS-SLAM](https://arxiv.org/html/2504.03886v1)
- **SSIM with masks:**
  - nerfstudio splatfacto zeroes both images before L1/SSIM, with the comment "This is a little bit sketchy for the SSIM loss". — [splatfacto v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
  - WildGaussians multiplies both D-SSIM and L1 by the binary mask. — [WildGaussians](https://arxiv.org/html/2407.08447)
  - T-3DGS applies a Hadamard mask to both SSIM and L1. — [T-3DGS](https://arxiv.org/html/2412.00155v2)
  - The SLS paper describes only a masked L1. — [SLS](https://arxiv.org/html/2406.20055v2)
  - NeRF On-the-go trains its uncertainty with an SSIM-based loss on 5×5 windows over dilated patches. — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
- **Test views:** NeRF-W's protocol fits appearance on the left half of each test image and scores the right half. — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)

### Inferences
- **The riskiest failure mode for this project is confirmation bias against high-frequency content.** In mis-posed images, texture and edges carry the largest residuals, so residual-driven trust regions will preferentially drop them. The map then loses the content that val PSNR rewards, which is the RobustNeRF / NeRF On-the-go finding transplanted to pose error.
- **A full-image `mask_path` in splatfacto changes ADC and opacity-reset dynamics without telling you:** gradient dilution, plus no recovery after resets. Masks should be paired with ADC changes, as every successful 3DGS method above did. Two candidates are pausing or delaying resets, and counting visibility only over unmasked pixels; neither has been tested here.
- **For SSIM, prefer per-pixel SSIM-map × mask (the WildGaussians / T-3DGS style)** over zeroing images, and normalise by the unmasked area. The latter is my suggestion, not taken from a paper.

### Gaps
- No paper found quantifies the effect of the SSIM-on-zeroed-images choice.
- No paper found isolates how many dB masks cost on content that test views see but training masks always excluded. Only qualitative statements (holes, blur) exist.

## Q4. Do residual-based masks confuse camera-pose misalignment with transient outliers? Has any paper tested such masks under pose noise, or warned that masks can hide pose errors instead of fixing them?

### Takeaway
I found **no paper that tests residual-based 3DGS/NeRF trust masks under controlled pose noise**. Every distractor-free 3DGS method assumes given COLMAP poses. The closest evidence points one way: transient/uncertainty modelling **absorbs pose misalignment when trained jointly with poses**.
- UP-NeRF: NeRF-W-style transient uncertainty roughly doubles rotation error (1.05° → 2.33°).
- NeRF-W and RobustNeRF both note that pose errors blur or erode their gains.
- The joint systems that work (UP-NeRF, WildGS-SLAM) **delay the mask** and **isolate its gradients from the pose**.

### Cited Findings
- **UP-NeRF on the circular dependency:** "To estimate camera poses accurately, images must be photometrically consistent without transient occluders", while handling inconsistency needs accurate poses.
  - In the ablation, replacing its isolated TransientNet with NeRF-W-style transient rendering + uncertainty raises rotation error **1.053° → 2.329°** and translation error **0.129 → 0.314**, and lowers PSNR **23.73 → 22.51**. The variant also changes the candidate head, so the effect is not fully isolated.
  - The fix: transients are modelled in 2D on features so "their gradients do not flow into the pose parameters", and the uncertainty weight ramps from 0 (10% of training) to 1 (50%). — [UP-NeRF](https://arxiv.org/html/2311.03784)
- **NeRF-W:** "incorrect camera poses (lamp post …) can result in blur", and the method "is also sensitive to camera calibration errors". — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
- **RobustNeRF:** "COLMAP's camera parameter estimates are only approximate". Moved tablecloths caused "perturbed camera parameter estimates", which the authors cite as one reason for the smaller gain on the apartment scenes. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
- **Robust GS:**
  - It models pose error as a distribution over poses rather than masking it.
  - Rendering from unadjusted test poses gives **14.82 dB vs 25.85 dB** after test-time pose and colour optimisation (1,000 steps).
  - On ScanNet++, adding pose optimisation adds 0.79 dB. — [Robust GS](https://arxiv.org/html/2404.04211)
- **WildGS-SLAM** disables uncertainty weighting in DBA for the first 12 keyframes because the MLP "has not yet been trained to identify uncertain regions". The predictor is trained with gradients detached from the map. — [WildGS-SLAM](https://arxiv.org/html/2504.03886v1)
- **SplaTAM** uses its trust mask (silhouette > 0.99) only for **pose tracking**, and maps with **all pixels**. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **TrustGS** stop-gradients its uncertainty calibration so the model cannot "raise uncertainty to avoid hard pixels". Heuristic image-trust weighting hurt held-out results in its ablation. — [TrustGS](https://arxiv.org/abs/2612.03164) (abstract-level)
- **PCM-NeRF** handles pose outliers at the **camera** level: uncertain cameras get damped pose updates, with no pixel masks. — [PCM-NeRF](https://arxiv.org/abs/2604.17831)
- **Erasing the Ephemeral [preprint]** jointly refines cameras and masks dynamic objects for street-view synthesis. Its abstract treats pose drift and moving objects as separate challenges. — [arXiv 2311.17634](https://arxiv.org/abs/2311.17634)
- **The distractor-free 3DGS papers fetched make no pose-error analysis:**
  - RobustSplat uses "the same camera matrices across all experiments" from COLMAP. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
  - WildGaussians assumes "known camera poses". — [WildGaussians](https://arxiv.org/html/2407.08447)
  - T-3DGS assumes "a set of posed images". — [T-3DGS](https://arxiv.org/html/2412.00155v2)
  - DeSplat and HybridGS give no analysis of pose error. — [DeSplat](https://arxiv.org/html/2411.19756); [HybridGS](https://arxiv.org/html/2412.03844)
  - SLS reports no pose-noise tests. — [SLS](https://arxiv.org/html/2406.20055v2)
  - RefineSplat notes only that COLMAP mismatches hurt initialisation. — [RefineSplat](https://arxiv.org/html/2606.29496)
- **Not every trust cue depends on poses:** NeRF-HuGS's SfM cue uses only how many images a feature is matched in. — [NeRF-HuGS](https://arxiv.org/html/2403.17537)

### Inferences
- **Image-space size of the project's errors.** This assumes fx ≈ 525 px and scene depths of 1–2 m; neither value comes from a fetched source.
  - Rotation L5 (7.34° / 4.44° RMS) shifts content by roughly 65 / 40 px.
  - Translation L5 (7.46 / 12.6 cm) shifts it by roughly 20–40 / 35–65 px, depending on depth.
  - Robust's residual 1.8–2.6 cm is about 5–14 px.

  These are **global, image-wide misalignments**, not localised outliers. A per-pixel residual mask cannot isolate "good" pixels in such an image. It will keep textureless pixels, whose residual is low whatever the pose, and drop edges and texture. That **hides** the pose error from the map rather than fixing it.
- **Pose-independent cues only, before correction.** Before pose correction, every multi-view consistency test (reprojection residual, depth agreement) is contaminated by the 20–65 px errors. The only valid trust cues are pose-independent:
  - TUM depth validity (zero depth = unknown, per the [nerfstudio depth convention](https://docs.nerf.studio/quickstart/data_conventions.html));
  - saturation;
  - blur/sharpness;
  - SIFT match frequency, as in NeRF-HuGS.

  These target blur and transients, not pose.
- **After Robust's correction (~5–14 px residual).**
  - **Residual masks** would mostly flag edges and fine texture. That is the confirmation-bias failure, which could cost more than it gains on Clean.
  - **DINOv2-patch masks** are largely blind to misalignments smaller than one patch. That is about 26 px at the original resolution for WildGaussians' 350-px input, i.e. 14 px × 640/350. Under small residual pose error they would behave as transient detectors, not pose detectors. In a static TUM scene they would then mostly be no-ops.
- **Joint (NF + mask).** UP-NeRF's ablation suggests that a mask optimised from the same photometric loss as the poses will absorb misalignment. It also starves the pose of the high-residual pixels it needs to converge. If done at all, copy UP-NeRF / WildGS-SLAM / SplaTAM:
  - **delay** the mask;
  - **detach** the mask predictor;
  - compute the pose gradient from **unmasked** (or differently masked) pixels;
  - apply the trust region only to the **map** update.

### Gaps
- No controlled experiment found that applies RobustNeRF / SLS / WildGaussians-style masks with synthetic pose noise and measures whether masks hide or reduce pose-induced error.
- No paper found measures how DINOv2-feature masks respond to sub-patch misregistration.
- Erasing the Ephemeral's full method (mask source, interaction with pose refinement) was not read beyond the abstract.

## Q5. Which have public code compatible with nerfstudio / gsplat, and under which licences?

### Takeaway
The most direct path is **nerfstudio's built-in `mask_path`**: static per-image masks with zero new code, though see the caveats in Q1 and Q3. The closest third-party code to this project's stack is:
- **DeSplat** (MIT, nerfstudio 1.1.3);
- **Splatfacto-W** (Apache-2.0, external nerfstudio package with a robust-mask flag);
- **SpotLessSplats** (Apache-2.0, standalone gsplat fork).

WildGaussians and RobustSplat build on the Inria 3DGS rasterizer, whose licence is non-commercial research/evaluation only. Licences for T-3DGS, HybridGS, RefineSplat, NeRF-HuGS, GS-W, AsymGS, NeRF On-the-go and WildGS-SLAM code were not verified.

### Cited Findings
- **nerfstudio native masks:** `mask_path` per frame, black = ignore, all images must have one, and "inefficient" memory use. — [nerfstudio docs](https://docs.nerf.studio/quickstart/data_conventions.html)
  - splatfacto v1.1.5 applies the mask by zeroing both images. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- **SpotLessSplats:**
  - Fork of nerfstudio-project/gsplat, **Apache-2.0**. Install from source (CUDA changes) and run `spotless_trainer.py`. Flags: `--loss_type robust`, `--semantics`, `--cluster`/`--no-cluster` (SLS-agg vs SLS-mlp), `--ubp`.
  - Needs SD features precomputed with a provided notebook, and filename prefixes clean / clutter / extra.
  - The README gives no gsplat version. — [SpotLessSplats GitHub](https://github.com/lilygoli/SpotLessSplats)
- **Splatfacto-W:**
  - External nerfstudio package, **Apache-2.0**. Install with `pip install git+https://github.com/KevinXu02/splatfacto-w`, then `ns-install-cli`.
  - Methods `splatfacto-w` and `splatfacto-w-light`. The robust mask is `--pipeline.model.enable_robust_mask True` (listed for `-light`).
  - The README asks for "the latest development version" of nerfstudio. — [Splatfacto-W GitHub](https://github.com/KevinXu02/splatfacto-w); [nerfstudio docs page](https://docs.nerf.studio/nerfology/methods/splatw.html)
- **DeSplat:** **MIT**, runs on the nerfstudio codebase (known issues refer to nerfstudio 1.1.3); method `desplat`. — [DeSplat GitHub](https://github.com/AaltoML/desplat)
- **WildGaussians:**
  - The renderer is built on the original 3DGS and Mip-Splatting code ("follow the license of 3DGS and Mip-Splatting"). It is integrated into NerfBaselines and does not mention nerfstudio or gsplat. — [WildGaussians GitHub](https://github.com/jkulhanek/wild-gaussians)
  - The 3DGS licence says the software "may be used 'non-commercially', i.e., for research and/or evaluation purposes only". The licensors are Inria and MPII. — [3DGS LICENSE](https://github.com/graphdeco-inria/gaussian-splatting/blob/main/LICENSE.md)
- **RobustSplat:** the codebase "follows the official Gaussian Splatting (3DGS)" (project page fcyycf.github.io/RobustSplat); no code licence is stated. — [RobustSplat](https://arxiv.org/html/2506.02751v3)
- **HybridGS:** built on gsplat and Taming-3DGS with custom CUDA kernels; repository github.com/Yeyuqqwx/HybridGS. — [HybridGS abstract](https://arxiv.org/abs/2412.03844); [HybridGS paper](https://arxiv.org/html/2412.03844)
- **T-3DGS:** code via the project page transient-3dgs.github.io; no licence stated. — [T-3DGS](https://arxiv.org/html/2412.00155v2)
- **RefineSplat:** GitHub WongiPark0628/RefineSplat. — [RefineSplat](https://arxiv.org/html/2606.29496)
- **UP-NeRF:** github.com/mlvlab/UP-NeRF. — [UP-NeRF](https://arxiv.org/html/2311.03784)
- **Bayes' Rays:** **MIT**, nerfstudio 0.3.1 / 0.3.3, NeRF models only (no splatfacto). — [BayesRays GitHub](https://github.com/BayesRays/BayesRays)
- **NeRF On-the-go:** built on the Mip-NeRF 360 (MultiNeRF) codebase. — [NeRF On-the-go](https://arxiv.org/html/2405.18715)
- **RobustNeRF:** implemented in MultiNeRF. — [RobustNeRF](https://arxiv.org/html/2302.00833v1)
- **Robust GS (Darmon):** no code release is mentioned. — [Robust GS](https://arxiv.org/html/2404.04211)

### Inferences
- **Cheapest experiment:** precompute per-image trust masks offline, after Robust's pose correction or from pose-independent cues, and feed them through `mask_path` into stock splatfacto v1.1.5.
- **Next step up:** port WildGaussians-style tricks into a splatfacto subclass, including a per-pixel SSIM map × mask and a predictor pause after opacity resets. This avoids the Inria licence, since only the ideas move, not the rasterizer.
- **DeSplat's nerfstudio-1.1.3 code is the closest working template** for modifying splatfacto's loss and densification under v1.1.x.

### Gaps
- Code licences were not verified for T-3DGS, HybridGS, RefineSplat, NeRF-HuGS, GS-W, AsymGS, NeRF On-the-go, WildGS-SLAM, FisherRF or RobustSplat.
- Whether Splatfacto-W installs cleanly on pinned nerfstudio v1.1.5 is unverified: its README asks for the dev version.
- The gsplat version that the SpotLessSplats fork is based on is not stated.
