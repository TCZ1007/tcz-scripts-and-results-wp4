# 论文参考数字（摘录）

本文件固定下 [../results.md](../results.md) 拿来对比的公开数字，这样不用相信我们的转录，也能核对这个对比。只抄了我们用到的几行（只有数字）；PDF 本身没有存放在这个工作区里。

## 来源

| 项目 | 值 |
|---|---|
| 论文 | Kerbl, Kopanas, Leimkühler, Drettakis. *3D Gaussian Splatting for Real-Time Radiance Field Rendering*. ACM TOG 42(4), 2023 |
| 文件 | arXiv:2308.04079**v1** PDF，`https://arxiv.org/pdf/2308.04079v1`（2026-11-16 下载） |
| 大小 | 35,829,709 bytes |
| sha256 | `f4c0c9f27e2d02b0265017f66049d471eb66cb50203bc918f51ba07d20cbbe11` |
| 提取方式 | `pdftotext -layout -f 14 -l 14`（Table 7–9）和 `-f 8 -l 8`（Table 1），读出后手动录入 |

核对方法：从同一个 URL 下载，检查 sha256，再和第 14 页（附录 D，"Per-scene error metrics"）及第 8 页比对。

## Table 7–9（第 14 页）：Tanks&Temples 和 Deep Blending 逐场景结果，只取 3DGS 的行

| Table | 指标 | 行 | Truck | Train | Dr Johnson | Playroom |
|---|---|---|---|---|---|---|
| 8 | PSNR ↑ | Ours-7k | 23.506 | 18.892 | 26.306 | 29.245 |
| 8 | PSNR ↑ | Ours-30k | **25.187** | 21.097 | 28.766 | 30.044 |
| 7 | SSIM ↑ | Ours-7k | 0.840 | 0.694 | 0.853 | 0.896 |
| 7 | SSIM ↑ | Ours-30k | **0.879** | 0.802 | 0.899 | 0.906 |
| 9 | LPIPS ↓ | Ours-7k | 0.209 | 0.350 | 0.343 | 0.291 |
| 9 | LPIPS ↓ | Ours-30k | **0.148** | 0.218 | 0.244 | 0.241 |

## Table 1（第 8 页）：数据集平均值，Tanks&Temples 列，3DGS 30K 行

| 行 | SSIM ↑ | PSNR ↑ | LPIPS ↓ |
|---|---|---|---|
| Ours-30K（T&T = Truck 和 Train 的平均） | 0.841 | 23.14 | 0.183 |

一致性检查：上表 Truck 和 Train 两列 Ours-30k 的平均值为 PSNR (25.187 + 21.097) / 2 = 23.142、SSIM (0.879 + 0.802) / 2 = 0.8405、LPIPS (0.148 + 0.218) / 2 = 0.183，在 Table 1 的打印精度内与其一致。所以这些 Truck 单场景数字正是 Table 1 背后的数字。

## 论文中说明的硬件

第 8 页："All results are reported running on an A6000 GPU"（所有结果均在 A6000 GPU 上运行得到）。
