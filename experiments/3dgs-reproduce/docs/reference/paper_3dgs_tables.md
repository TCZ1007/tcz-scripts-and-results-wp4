# Paper reference numbers (excerpt)

This file pins the published numbers that [../results.md](../results.md) compares against, so the
comparison can be checked without trusting our transcription. Only the rows we use are copied
(numbers only); the PDF itself is not stored in this workspace.

## Source

| Item | Value |
|---|---|
| Paper | Kerbl, Kopanas, Leimkühler, Drettakis. *3D Gaussian Splatting for Real-Time Radiance Field Rendering*. ACM TOG 42(4), 2023 |
| File | arXiv:2308.04079**v1** PDF, `https://arxiv.org/pdf/2308.04079v1` (downloaded 2026-11-16) |
| Size | 35,829,709 bytes |
| sha256 | `f4c0c9f27e2d02b0265017f66049d471eb66cb50203bc918f51ba07d20cbbe11` |
| Extraction | `pdftotext -layout -f 14 -l 14` (Tables 7–9) and `-f 8 -l 8` (Table 1), read off and typed here |

To verify: download the same URL, check the sha256, and compare with page 14 (appendix D,
"Per-scene error metrics") and page 8.

## Tables 7–9 (page 14): Tanks&Temples and Deep Blending, per scene, 3DGS rows only

| Table | Metric | Row | Truck | Train | Dr Johnson | Playroom |
|---|---|---|---|---|---|---|
| 8 | PSNR ↑ | Ours-7k | 23.506 | 18.892 | 26.306 | 29.245 |
| 8 | PSNR ↑ | Ours-30k | **25.187** | 21.097 | 28.766 | 30.044 |
| 7 | SSIM ↑ | Ours-7k | 0.840 | 0.694 | 0.853 | 0.896 |
| 7 | SSIM ↑ | Ours-30k | **0.879** | 0.802 | 0.899 | 0.906 |
| 9 | LPIPS ↓ | Ours-7k | 0.209 | 0.350 | 0.343 | 0.291 |
| 9 | LPIPS ↓ | Ours-30k | **0.148** | 0.218 | 0.244 | 0.241 |

## Table 1 (page 8): dataset averages, Tanks&Temples column, 3DGS 30K row

| Row | SSIM ↑ | PSNR ↑ | LPIPS ↓ |
|---|---|---|---|
| Ours-30K (T&T = mean of Truck and Train) | 0.841 | 23.14 | 0.183 |

Consistency check: the mean of the Truck and Train Ours-30k columns above is
PSNR (25.187 + 21.097) / 2 = 23.142, SSIM (0.879 + 0.802) / 2 = 0.8405, LPIPS (0.148 + 0.218) / 2 = 0.183,
which matches Table 1 to its printed precision. So the per-scene Truck numbers are the ones behind Table 1.

## Hardware stated in the paper

Page 8: "All results are reported running on an A6000 GPU".
