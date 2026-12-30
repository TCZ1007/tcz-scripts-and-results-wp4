# WP4 附录的数据

写给组员：附录要用的最终数字，由 [`make_appendix_results.py`](make_appendix_results.py) 从实验记录算出，没有手抄。正文的数在 [`README.md`](README.md)。

**状态（2026-12-30）**：附录的训练、验证集和测试集打分都已完成，没有失败。判定写于各自的测试集打分之前，以验证集为准。第 8 节是 12-30 加的。报告正文从 12-30 起改用步长为 L 的 Method A，其中 168 次在另一台电脑上训练，不在这里（另外 24 次就是第 2 节的 L）；这里的 Method A 除注明的以外都是步长 H。

除注明的以外，数字都是 PSNR 的差（dB），格式 **desk / office**，三个种子（4、5、6）先按同一种子相减再取中位数；渲染时直接用给定的评测位姿。每个种子和 SSIM、LPIPS、位姿误差在 [`appendix_scores_per_seed.csv`](appendix_scores_per_seed.csv) 和 [`appendix_scores_median.csv`](appendix_scores_median.csv)。

## 要点

- 步长为 H 的 Method A（[`README.md`](README.md) 用的）加上深度损失和对极约束，在 Clean 和三种抖动的每一档上仍低于 Method B。
- **H 不是 Method A 最好的步长。** 换成 L 或 S 后差距明显缩小，desk 的 L5 抖动上有几格高于 Method B。
- **先优化每张评测图的位姿再打分，带深度损失的 Method A 在 Clean 和三种 L5 抖动上都高于 Method B。** Method B 的优势只对"直接用给定位姿渲染"成立。
- Method B 对单独的尺度漂移不作修正，原样返回输入。
- 步长为 H 的 Method A 加上深度损失和对极约束，修不好漂移：朝向漂移三档和平移漂移 L3 都比不修正（Frozen）低，平移漂移 L4、L5 没有定论。

## 1. Method A 在各档抖动上

{{AB}}

## 2. Method A 的步长

B 减（Method A + Depth + E）。学习率：H 旋转和平移都是 1e-3（[`README.md`](README.md) 用的），L 都是 1e-4，S 旋转 1e-3、平移 1e-4，D 同 H、训练 20 % 到 50 % 之间衰减到 0.1 倍。

{{STEP}}

训练位姿的误差，相机中心（cm）、旋转（°），均方根，不对齐：

{{POSES}}

## 3. 深度损失和对极约束（E）的作用，测试集

{{LOSS}}

## 4. 先优化评测位姿再打分，验证集

从给定的评测位姿出发，地图不动，优化 300 步。只报告，不参与判定；测试集上没有做。

{{TTO}}

## 5. 尺度漂移

正文的测试分数看过以后按用户要求加的（规则 23.45），Method B 没有改。

档位 L3、L4、L5：desk 0.366、1.62、7.21 %，office 0.259、1.15、5.10 %。差为 0 表示 Method B 原样返回输入，不代表修好了。

{{SCALE}}

训练位姿的误差，相机中心（cm）、旋转（°），均方根，不对齐：

{{SPOSE}}

## 6. 四种退化同时出现

{{SHOW}}

## 7. Method B 的消融和其他对照

{{ABL}}

## 8. Method A 在漂移上

所有测试分数看过以后按用户要求加的（规则 23.46）：步长 H，带深度损失和对极约束。Method B 没有改。

{{ADRIFT}}

判定（验证集）：朝向漂移三档和平移漂移 L3，两个场景、三个种子都比 Frozen 低；平移漂移 L4、L5 对 Frozen 没有定论。Method B 比它高的有五个条件成立，平移漂移 L4 上 desk 的一个种子低 0.09 dB，只算保持。测试集上 36 个 run 全部是 Method B 更高。

L3 上 Method B 减它的差，就是 Frozen 减它的差，因为 Method B 在 L3 原样返回输入。

训练位姿的误差，相机中心（cm）、旋转（°），均方根，不对齐：

{{APOSE}}

## 重新生成

在仓库根目录运行 `python wp4_final_results/make_appendix_results.py`，不需要 GPU。文字改在 `APPENDIX.template.md` 里，`APPENDIX.md` 会被覆盖。
