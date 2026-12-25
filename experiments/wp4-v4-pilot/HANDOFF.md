# Handoff：WP4 第四轮，2026-12-25 13:00（1a、1b 的 7 种配置、组合条件和曝光的对照已打分；真实漂移和抖动的检验做完，等用户决定要不要采用第五版；编排 v7 在训 L3、L4）

仓库 `F:\ETH\Vision Algorithm\scripts-and-results`，分支 **`wp4-v4-pilot`**，推送到用户自己的公开仓库
`TCZ1007/tcz-scripts-and-results-wp4`（远端名 `personal`；用户确认公开）。组织仓库 `origin` 没有写权限（403），不推。
每次提交后推送：`GIT_TERMINAL_PROMPT=0 timeout 120 git push -q personal wp4-v4-pilot`。提交信息末尾加
`Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`。上一版交接在提交 `9d3f3362`。

## 0. 正在运行（新会话先看这里；2026-12-22 03:00 更新，之后多次补充）

**12-25 13:20 补充（最新）：用户问，真实里程计的输入用了整段视频，"只需要很少的图"这个优点是不是没有了（规则 23.39，事后，只算轨迹；`scripts/diag_images_only.py`，`outputs/diagnostics/images_only.jsonl`）**
- 用户说得对，这句话不能一般地说：输入是 Open3D 在整段视频上算的，而且 40 段里有 5 段不看视频就有 20 % 到 37 % 的图没有位姿（标准 c 没过）。
- 但精度不来自视频：完全不给里程计、只用训练图，37 / 40 段不更差，中位数 1.58 cm、0.66°（有里程计 1.76、0.68）。desk、office 上所有图都有位姿，轨迹和训练地图用的那条只差约 0.1 cm、0.04°。所以补全版在真实里程计上是从图像重新测一遍，不是在修里程计。
- 真实里程计这个输入在差的一头（office 60 秒时 190 cm、41°；ARKit 约 17 cm、0.5°），是压力测试，不是典型情况。写作时放附录，不当主要卖点。
- 写作时可以说的：给同样的训练图，我们在 office 放得下全部 186 张，ORB-SLAM3 只有 26 % 到 66 %；有整段视频时 ORB-SLAM3 更准。没有和 COLMAP 一类的离线重建比过，审稿人可能会问。

**12-25 13:08 补充：用户问为什么修真实里程计时我们的位姿和严格分数不如 ORB-SLAM3（事后核对已有的位姿，没有训练；`scripts/diag_pose_accuracy.py`，`outputs/diagnostics/pose_accuracy.txt`）**
- 只有 office 更差：严格分数 17.93 对 19.28 dB（ORB-SLAM3 在 Clean 上三个种子的平均），desk 是 14.79 对 13.20。
- Method B 从来不比 ORB-SLAM3 测得更准。它的优势是保留输入里对的部分（旋转抖动时位置误差 0.0 cm，平移抖动时朝向误差 0.00°），以及知道航向漂移的形式。两样都抖时（混合 L5）office 剩 2.3 cm、0.76°，ORB-SLAM3 是 0.8 cm、0.55°，主实验里严格分数就低 1.1 dB。
- 真实里程计（office 输入误差 RMS 120.8 cm、29.6°）没有对的部分可以保留，只剩图像测量：补充后 office 3.6 cm、1.21°，desk 2.0 cm、1.64°（ORB-SLAM3 1.1 cm、1.99°）。
- 摆放：上面的 ORB-SLAM3 是用准确位姿摆的，我们只从第一张图的位姿出发。两边都整体对齐一次以后 office 仍低 1.2 dB，所以摆放不是主要原因。按主实验的规则（摆到给定的位姿上），ORB-SLAM3 会被摆到错的里程计上：desk 39 cm、12° 到 15°，office 96 cm、24°。
- 较可能的原因是图像数：ORB-SLAM3 跟踪整段录像（office 2418 帧），我们只配对 186 张训练图；只给它这 186 张时它只放得下 26 % 到 66 %（`orb_train_only.txt`）。没有验证过给我们加中间帧会怎样。
- 写作时不要说 Method B 的位姿比 ORB-SLAM3 准。报告现在的写法没有这么说，不用改。

**12-25 13:00 补充：真实的漂移和抖动能不能修、是不是缺了一环（用户的问题）；轨迹上检验了五次，GPU 小检查 13 次训练，另加一种打分（规则 23.38）。报告没有改（用户说先不改，等说了再改）**
- **结论**
  - 真实误差的样子和 WP2 的模拟不同。漂移：真实里程计每一步各错各的，还偶尔错一大步；"每米固定偏一点"只像没标定好的轮子。抖动：逐张定位的误差多数很小（中位数 1 到 3.5 cm、0.4° 到 1.6°），但有 5 % 到 20 % 的图错得很离谱。
  - 所以 Method B 的漂移模型是一个真实的局限：在 252 个真实误差和重放的输入上（k4），它的漂移模型改善 179 个、弄坏 64 个。抖动的修正没有用到长相。
  - 缺的有两环。一是修法：每个相机都要能自己动，离谱的单张要先认出来（规则 23.31、23.32）。二是先问"图像的测量能不能信"：连不连得成一片，互相矛盾不矛盾，有没有长得像的地方造成的错误回环（23.34 到 23.36）。ORB-SLAM3 逐帧跟踪、跟丢了就另开地图、回环要三个关键帧都验证，做的正是第二环；它从头到尾不用输入的里程计。
- **五次检验**（每次的录像都是第一次用，标准都写在计算之前；全部是 k4 或 k4 到 k6 的轨迹误差，在范围内的录像上计数；"好 / 坏"是改善和弄坏的输入数）：

  | 规则 | 录像 | 准确位姿原样返回 | 真实漂移（RGB-D 里程计） | 真实抖动 | 漂移加抖动 | 重放的轮式误差 | 判定 |
  |---|---|---|---|---|---|---|---|
  | 23.32 第一版 | ETH3D 11 段 | 11 / 11 段 | 7 段里 4 好 2 坏 | 10 组里 6 好 1 坏 | 6 / 6 好 | 28 组里 24 好 3 坏 | 没通过 |
  | 23.34 第二版 | ETH3D 5 段 | 4 / 5 段 | 5 段里 2 好 2 坏 | 5 组里 3 好 2 坏 | 都好 | 20 组里 16 好 4 坏 | 没通过 |
  | 23.35 第三版 | 15 段，3 段在范围内 | 15 / 15 段 | 只有 2 段，不够数 | 6 / 6 好 | 3 组里 2 好 1 坏 | 12 组里 8 好 4 坏 | 没全过 |
  | 23.36 第四版 | 35 段，13 段在范围内 | 34 / 35 段 | 13 段里 12 好 0 坏 | 26 / 26 好 | 13 / 13 好 | 52 组里 50 好 1 坏 | 没全过，三项"能" |
  | 23.37 第五版 | Replica 6 段（上一行里的） | 6 / 6 段 | 6 / 6 好 | 12 / 12 好 | 6 / 6 好 | 24 / 24 好 | 全部通过 |

  第五版只改两处"修不修"的检查，在 Replica 上没有用到；它在 23.36 其余 7 段上把没过的 4 个输入都修好了，但那是看着改的。
  **要一起说的限定**：第四次的 13 段里 12 段是渲染的（ICL-NUIM、Replica），唯一的真实相机 kidnap_1 第四版没有修动（404.8 cm 不变，第五版到 18.4 cm，事后）。也就是说，通过的盲测是在渲染的录像上；真实相机的 29 段都在开发中看过。分开数（第五版，范围内的全部输入，中位数）：
  真实相机（开发）漂移 22.5 cm、9.2° → Method B 13.5、5.0 → 3.5、1.4，抖动 4.6、2.7 → 4.2、2.4 → 1.4、0.9，叠加 33.5、15.8 → 20.5、7.8 → 5.2、2.6；渲染 12 段（没看过）漂移 26.3、6.9 → 22.5、6.5 → 2.3、0.7，抖动 4.8、1.4 → 4.0、1.0 → 1.7、0.4，叠加 29.8、8.1 → 24.9、7.8 → 5.9、1.1。这六类没有一个输入变坏。采用之前最好再找一批没看过的真实相机录像检验一次。
- **GPU 小检查（规则 23.33、23.38；k4，验证集，desk / office；全部数字在规则文件的两张表里）**
  - 真实的 RGB-D 里程计：Method B 11.71 / 13.02 dB，补充后 14.79 / 17.93，准确位姿 22.57 / 23.66。每张测试图先对准再打分（TTO）：20.94 / 21.77，补充后 26.94 / 26.50，准确位姿 25.09 / 25.71，ORB-SLAM3（Clean）23.96 / 26.54。地图修好了，严格分数没有跟上。
  - 严格分数为什么低：desk 上动捕的相机朝向和图像差一个固定的约 1.9° 倾角（ORB-SLAM3 k5 也量到 1.5° 左右，同方向），office 约 0.4°。整段录像只用一个对齐（12 个数，不看测试图）后，补充是 19.69 / 19.77 dB；剩下的是逐张 0.7° 左右的差别。
  - 知道漂移形状值多少：航向漂移 L5，Method B 比不修高 8.70 / 8.58 dB，不告诉它形状只高 0.79 / 4.63；TTO 后不用形状的反而高（26.87 / 26.29 对 25.11 / 25.66）。
  - 混合抖动加航向漂移 L5：Method B 高 1.78 / 0.97 dB，补充高 4.08 / 2.96。office 平移漂移 L5：Method B 高 0.09 dB，补充高 4.59。
  - desk 的真实抖动：补充的位姿更准、LPIPS 更好、TTO 高 1.28 dB，但严格分数比 Method B 低 0.64 dB（用一个对齐后高 0.83 dB）。
  - 再往前一环（所有配对点一起优化，光束法平差的简化版）：真实相机的 20 段对齐后 1.7 cm、1.17° 到 1.6、1.23，没有用；渲染的 6 段 1.8、0.41 到 1.1、0.29。没有采用。
- **Method B 自己动准确位姿的录像**（规则里都写了）：到现在 110 段录像里有 3 段：motion_1（有东西在动）18.7 cm、4.17°，nui_lr1 2.0 cm、0.27°，fr3_nostructure_texture_far 1.4 cm、0.00°。至少有 10 条回环的 76 段里是 3 段。第五版这 3 段都原样返回。
- **采用第五版要做的事（等用户决定）**：主实验里 Method B 解过的 258 个输入（含曝光、模糊叠加的和错开的）都过了一遍，240 个的位姿不变，没有一个被判为不能用，要重训 18 次，约 2.5 小时：office 平移漂移 L5 三次，混合 L5 加平移漂移 L5 六次，混合 L5 加航向漂移 L5 六次，office 混合 L4 加航向漂移 L4 三次；再加打分和正文的方法一节。测试集还没有打过分，所以现在采用不算作弊，但要写明是事后加的，五次检验一起报。
- **修不了的**：110 段录像里 41 段满足范围条件（29 段真实相机、12 段渲染），其余原样返回：34 段的回环不到 10 条，25 段的图连不成一片（包括 TUM 的机器人录像），7 段的测量互相矛盾（多数是有人走动），2 段有错误的回环，1 段缺数据没有算；一条测量也碰不到的图；回环只差不到 1 σ、但沿整条轨迹加起来很大的漂移（nui_lr2 剩 41 cm）；相机周围多数东西都在动。
- **报告里可能要改的地方（等用户说改再改）**：
  1. `wp4.tex` 第 489 行说 Method B 在另外 18 段录像上都原样返回准确位姿：对那 18 段仍然成立，但现在知道 110 段里有 3 段例外，附录第 575、1054、1095、1101 行附近的同类说法也要补；
  2. 航向漂移的增益（L5 约 +8.7 / +8.5 dB）要写明是"漂移的形状和模型一致"时的结果，附录放上不用漂移模型的对照；
  3. 局限一节：真实里程计要用每个相机自由的位姿图，附录放五次检验的表和 GPU 小检查；
  4. 外部对照：ORB-SLAM3 的严格分数里，office 约 3 dB、desk 约 5 dB（k5）来自动捕相机的固定倾角（规则 23.38，k4 到 k6），"B 减 ORB-SLAM3" 不能全读成轨迹更准；附录可以放那张表；
  5. 如果采用第五版：方法一节加"范围检查"和"每步自由"两段，四种条件的数换掉。
- **队列**：09:11 到 12:44 为 GPU 小检查暂停，`levels` 33 / 120。预计打完分：`levels` 12-25 23:20；`followup` 12-26 06:20；`a_levels` 11:40；TTO 和 `ablation` 12-27 01:30；`show` 04:00；`a_variants` 23:30；`schedules` 12-28 13:30；`robust_plain` 15:30；之后是测试集打分（约 5 小时）和耗时测量（约 2 小时）。
- **文件**：`scripts/real_errors.py`（v1）、`real_errors_v2.py`、`real_errors_v3.py`（v3，`torn=3` 是 v4）、`real_errors_v5.py`、`real_errors_test.py`、`real_errors_gpu.py`、`real_errors_gpu.sh`；`align_score.py`；逐行的结果 `outputs/diagnostics/real_errors_*.jsonl`（`_conditions` 是第五版过一遍 258 个条件），GPU 的分数 `real_errors_gpu.json`、`real_errors_align.json`。下载的录像都删了，要重算得重新下载（来源写在规则 23.32 到 23.36）。

**12-25 05:50 补充：补跑的准备做完；报告通读一遍，给后面每个阶段的结果都留好了位置**
- **补跑（`followup`）的准备** 05:41 全部通过（301 步，输入与单独条件逐位相同）。72 格里 B 原样返回 15 格，实际要训 57 次，`levels` 之后自动开始。
- **附录的新位置**（`make_results.py`、`build_report.py` 的 `TABLES`，打完分后 `mkrep.sh` 自动填；用随机数在内存里试填过，全部表都能填满）：
  - `tab:wp4-exposure`：去掉"seeds"一列（原意是已打分的种子数，会被读成"三个种子都提升"），换成"better runs"（六次里几次更好）；加三种 L5 抖动、B 修正后的位姿（`e1s_plain`，`ablation` 阶段）、简化位姿图（`robust_plain`）；
  - `tab:wp4-ablation`：加"Pose correction alone, without the exposure gain"（`e1s_plain` − `plain`）；`tab:wp4-combined`：加展示格子（`show4`）；`tab:wp4-opt`：H+Depth+E 有 TTO 后自动出现；
  - 新表 `tab:wp4-a-levels`（Method A 的四种配置和 B 在 L3 到 L5 上，规则 23.17，`a_levels` 和 `a_variants`）、`tab:wp4-schedules`（四种步长，规则 23.16，`schedules`）。
- **已有数据里补写进附录的三条**（都是规则要求报告的）：
  - 不加曝光变化时，增益在 L5 抖动、位姿不修的情况下作用不一致（单次 −0.67 到 +0.37 dB）；预测的增益与最合适的增益差 0.16 到 0.51 档（RMS），Clean 上 0.05 到 0.09，B 修完后 0.07 到 0.13（`expoP.json` 的 `gain_minus_oracle_ev`，第 13 节的诊断量，不参与任何判定）；
  - 模糊 L6：Frozen 的 PSNR 比 Clean 高 0.13 / 0.15 dB（规则 23.7 第 5 条，不需要修正），但 LPIPS 每次都升，中位数 +0.04 / +0.03；
  - 错开的 3 × 3（只算轨迹）：每个分量在 L4、L5 上全部判为要修（各 18 / 18），在 L3 上全部不修（0 / 18），与另一个分量的档位无关。
- 现在 156 个数一致、3 个待定（耗时），49 条说法全部成立，8 种摆放都能编译。备份 `old_versions/*.before_gainparts_20261225`、`*.before_slots_20261225`。

**12-25 04:40 补充：曝光的对照打完分，报告里的曝光数换成三个种子的；补跑名单已定；用户仍外出，由助手自主决定**
- **正在跑**：编排 v7 的 `levels`（L3、L4 的 Frozen 和 B，120 次，04:21 起）；补跑的准备同时在 CPU 上做（`prep_2xchk.log`、`chain_cpu6.log`）。按每次 7.2 分钟（Method A 的变体约 11 分钟）重新估的打完分时间：
  `levels` 12-25 19:30；`followup`（72 格，B 原样返回输入的格子不另训，约 58 次）12-26 02:45；`a_levels`（36）08:00；TTO 和 `ablation`（84）22:00；`show`（18）12-27 00:30；`a_variants`（108）20:00；`schedules`（72）12-28 10:00；`robust_plain`（18）12:00。之后是测试集打分（约 5 小时）和耗时测量（约 2 小时）。
- **曝光（验证集，Frozen 带增益减 plain，中位数 fr1 / fr3）**：L5 +1.15 / +1.87（6 对全正，成立，k6 同向；原来只有 k4、k5 时是 +0.97 / +2.28）；Clean +0.20 / +0.18（保持）。L3、L4 的 plain 已训完，等 `levels` 里的 Frozen。
  plain 在 L3 上只比 Clean 低 0.15 / 0.04 dB，能补回来的很少，所以 L3 很可能达不到 0.3 dB 的界限；到时照实写"在强曝光变化下有效，弱的时候没有可测的作用"，不改规则。
- **"不放大"的正式判定（规则 23.18）**：航向 + 模糊通过。没通过的三个：混合 + 模糊（fr1 修完的误差多 0.23 cm、0.19°）；混合 + 曝光（曝光修正的增益少 0.43 / 0.61 dB）；航向 + 曝光（位姿修正的增益少 1.03 / 1.10、曝光修正的增益少 0.97 / 1.55 dB）。三个各补 L3、L4。
- **新的结论**：位姿有误差时曝光修正的作用变小（+0.60 / +0.91 和 +0.12 / +0.32 dB，12 对全部比位姿准确时小），位姿修正的精度却不受曝光影响（两个组合修完的误差最多差 0.05 cm、0.03°）。
- **报告的改动**（备份 `old_versions/*.before_exposure_20261225`）：
  - `overleaf/wp4.tex`：WP4-A 的 Results 换成三个种子的数（红色删除线加黄底），蓝句只剩 L3、L4；"Combined Degradations" 加一段曝光修正在位姿误差下的作用（标黄），指向 `tab:wp4-exposure`；
  - `overleaf/appendix.tex`："Combined conditions" 里写上第 2 条的结果；"Training without the exposure gain" 改成黑的，只剩 L3、L4 一句是蓝的；`tab:wp4-combined` 加上 L3、L4 的行（`make_results.py` 的 `COMBINED`），`levels` 和 `followup` 打完分自动填；
  - `drafts/` 的总结里曝光的数也换了，三段草稿都不再有蓝色；`check_numbers.py` 加 5 条说法。现在 147 个数一致、3 个待定（耗时），45 条说法全部成立，8 种摆放都能编译。
- **`levels` 打完分后按顺序做**：
  1. WSL 里 `bash scripts/after_scoring.sh <代码包>`；
  2. 正文：WP4-A 的蓝句（曝光 L3、L4，按规则 23.7 第 4 条判）；Jitter 一段后面的蓝句（L3、L4 的抖动，最小能修的档位），指向 `tab:wp4-jitter`；漂移 L3；图 `wp4_results` 要组员用新数据重画；
  3. 附录：`tab:wp4-exposure` 前的蓝句；"Combined conditions" 里抖动加漂移的 L3、L4；`tab:wp4-jitter`、`tab:wp4-drift`、`tab:wp4-combined` 自动填；
  4. 更新各 README、`EXPERIMENTS.md`、本文件，提交推送；挂上 `followup` 的提醒。

**12-25 00:20 补充：组合条件打完分，正文 "Combined Degradations" 写好（标黄，等用户接受）；用户仍外出，由助手自主决定**
- **正在跑**：编排 v7 的 `exposure`（不带增益的 Frozen，38 次，12-24 23:53 起）。预计打完分的时间：`exposure` 12-25 04:30；`levels`（L3、L4 的 Frozen 和 B，120 次）20:15；`followup`（按现在的数约 39 次）12-26 01:30；
  `a_levels`（36）07:00；TTO 和 `ablation`（84）约 21:00；`show`（18）23:30；`a_variants`（108）和 `schedules`（72）12-28 夜里；`robust_plain`（18）12-29 凌晨。之后是唯一一次测试集打分（约 5 小时）和空闲机器上的耗时测量（约 2 小时）。
- **组合条件（96 次，验证集，中位数 fr1 / fr3）**：B 比 Frozen 高：混合 + 曝光 +3.97 / +4.72，混合 + 模糊 +4.34 / +4.37，航向 + 曝光 +7.63 / +7.49，航向 + 模糊 +8.73 / +8.65，全部成立、k6 同向；24 个输入的判断和没有图像退化时一样。
  混合 + 航向漂移 +1.78 / +0.99（成立）、混合 + 平移漂移 +0.75 / +0.42（保持，6 次里 1 次为负）：只修抖动，漂移留下，LPIPS 和深度误差 12 次全部下降。错开的两种 12 / 12 次只修 L5 的分量。
- **"不放大"测试现在的状态**：航向 + 模糊通过；混合 + 模糊没通过（只因 fr1 修完的误差多 0.23 cm、0.19°，增益不变）；航向 + 曝光的增益少 1.03 / 1.10 dB，第 1 条已不满足；混合 + 曝光满足第 1、3 条。后两个等 `exposure` 才有正式判定。
  没通过的组合由编排自动补 L3、L4（`followup`）。航向 + 曝光少掉的 1 dB 是曝光压低了上限（事后核对，`scripts/diag_combo_ceiling.py`）：B 离"同样曝光、准确位姿"的地图 0.08 / 1.03 dB，没有曝光时 0.23 / 1.35 dB。
- **报告的改动**（备份 `old_versions/*.before_combined_results_20261225`）：
  - `overleaf/wp4.tex`：蓝色的占位换成两段结果（标黄）。其中 `\cref{tab:wp4-combined}` 指向附录的新表，要等附录合并后一起贴，否则显示 "??"；
  - `overleaf/appendix.tex`：表 `tab:wp4-combined` 填满；在 `sec:app-wp4-protocol` 加一段 "Combined conditions"（"不放大"的标准和结果、错开的档位），等 `exposure` 和 `followup` 的一句标蓝；合并组员的附录时要保留这一段；
  - 附录新表 `tab:wp4-jitter`（`make_results.py` 的 `table_jitter`）：抖动 L3 到 L5 上 A（H）和 B 比 Frozen 高多少、B 修正前后的误差；L3、L4 等 `levels`（B）和 `a_levels`（A）打完分自动填，正文等 L3、L4 的那句写好后指向它；
  - `check_numbers.py` 加了两种数字（`cd`、`gd`/`gm`）和 12 条说法，现在 140 个数一致、3 个待定（耗时），40 条说法全部成立。
- **`exposure` 打完分后按顺序做**：
  1. WSL 里 `bash scripts/after_scoring.sh <代码包>`；
  2. 正文 WP4-A 的 Results：两个场景的数换成三个种子的，删掉 "for k4 and k5" 和蓝色的一句，补 L3、L4；附录表 `tab:wp4-exposure` 和它前面的蓝段改成黑的；附录 "Combined conditions" 里关于曝光增益的蓝句改成结果；`drafts/` 里总结的蓝句也改；
  3. 更新各 README、`EXPERIMENTS.md`、本文件，提交推送；挂上 `levels` 的提醒。

**12-24 17:30 补充：用户外出，以下由助手自主决定；组合条件和测试视角的表已备好；规则 23.28 到 23.30 已评**
- **规则 23.28 的结果（事后，只算轨迹）**：图像噪声 L5 使回环少 39 %，但 36 个输入里 34 个的判断不变，6 个准确的输入全部原样返回。
  只用每第四帧时，抖动和航向漂移的 24 个输入误差都还在减小，但减得比主实验少；6 个准确的输入里有 1 个（desk k4）的朝向被改动 0.66°。写进附录 "Image noise and fewer frames"。
- **规则 23.29 的结果（事后，只算轨迹）：Method B 不适用于真实里程计的误差。** 17 段有足够回环的录像，里程计误差中位数 60.9 cm、19.0°；B 在 9 段上改善、3 段上有一种误差变差，剩 22.9 cm、8.7°；
  标准的位姿图（相信相邻的输入位姿，用同样的测量）17 / 17 改善，剩 9.8 cm、2.6°，每段都比 B 准。准确的位姿 B 20 / 20 段原样返回。写进附录 "Poses from a real odometry"，消融的 "A pose graph instead of the drift model" 加了一句指向它。
  第一次运行因为解算里的旋转对数不支持 180° 中断，补充在看到任何判断之前写进规则。
- **规则 23.30 的结果（事后，只算轨迹）：Method B 的判断也能管标准位姿图，但只是"部分能用"。** 准确位姿 51 / 51 原样返回，里程计没有变差；按原办法定出的门槛 80 % 偏严，17 段里只有 9 段改善，剩 16.7 cm、5.5°。写进附录同一段之后，正文不提。
  准确位姿的 η 最高 54.5 %，多数里程计在 66.7 % 以上，中间有空档，但这是事后看到的；以后要用，先换没看过的录像检验。
- **正文 `overleaf/wp4.tex` 的 Limitations 加了两句（标黄，等用户接受）**：只用每第四帧时 6 次里有 1 次改动了准确的朝向；标准位姿图修真实里程计的漂移比 Method B 好。其余和用户早上拿到的版本相同，改之前的备份是 `old_versions/wp4.tex.before_limits_20261224`。
- **附录多了两张表**：`tab:wp4-combined`（四个组合条件，打完分后自动填）；`tab:wp4-test`（正文的比较在测试视角上各算一遍，最后那一次测试打分后自动填，之前是蓝色的"–"）。正文仍用验证视角的数。
- **耗时**：`scripts/final_times.sh <代码包> cpu|gpu|show`，训练和打分全部结束后在空闲的机器上跑一次（机器忙时拒绝启动；cpu 约 15–30 分钟，gpu 约 75 分钟）。
  **正文的耗时一句到时要改写**：现在单独写出来的 38 s 匹配其实已经包含在修正的总时间里；真正在总时间之外的是相邻帧和回环的匹配缓存（12 s 和 62 s，与训练同时测的）。
- **`combined` 打完分后按顺序做**：
  1. 在 WSL 里运行 `bash scripts/after_scoring.sh <代码包>`（十几秒，以后每个阶段打完分都用它）：用仓库里修好的打分程序重新出表并拷进仓库，拷逐次记录并核对，重建报告、核对正文的数字。
     重新出表是必要的：编排用的是它自己的旧代码包，会把 `mix5+exp5` 和 `yaw5+exp5` 错写成 "amplified"（这两个要等 `exposure` 才能判定）；
  2. 写正文的 "Combined Degradations"（替换蓝色的占位，新字标黄）。
- **等用户决定**：Related Work 里关于 WP4 的一句换不换；真实里程计上要不要训练（desk、office × Frozen、A、B，18 次，约 3 小时）；23.29 的结果出来后建议不训，轨迹已经说明问题。
- **自主决定的**：简化的位姿图只留在附录；`show`（18）和 `robust_plain`（18）留在队列最后，12-28 之前不用决定；"有空再做"的第 3 项（A 整体对齐后重新打分）不做，现在的打分程序只有不带曝光的那个分支，要改 1–2 小时，只换来附录的一句话，第三轮已有这个数。
- 摘要、引言、总结里关于 WP4 的几句有了本地草稿（`report_wp4/drafts/`，不进 git）。整份报告的这三处现在都还空着。

**12-24 11:10 补充：Robust 打完分；用户决定 Method B 不加深度损失；第三段 Related Work 的改法**
- **B 减 Robust**（k4 / k5 / k6，中位数 fr1 / fr3）：Clean +4.10 / +3.28（成立，k6 同向）；旋转 L5 +0.02 / −0.28（未定）；平移 L5 +0.61 / +0.92（保持，office 的 k6 反向）；混合 L5 −0.04 / −0.09（保持，k6 不同向）。
  B 的相机中心误差和旋转误差 24 对全部更小；但旋转和平移抖动下 B 的 LPIPS 12 对全部更高，desk 的深度误差 12 对全部更高。所以在抖动上 B 的图像不比 Robust 好，稳定的优势只有不动准确的输入（Robust 没有回环，漂移也修不了）。写进附录 F，不进正文。
- **正在跑**：`combined`（组合条件，95 次），预计午夜前后打完分。
- **用户的决定（12-24 上午）**：
  - Method B 不加深度损失（配置 `e1h_depth` 不建），队列不变；
  - 抖动的门槛不加绝对上限（min）：原因和数见规则 23.24 里 10:26 的一条和 `scripts/diag_raw_eta.py`；
  - 正文不解释门槛怎样自适应（用户觉得机制本身很直观）。所以 `overleaf/wp4.tex` 和早上给用户的版本相同，Overleaf 上不用更新。
- **附录 F（只改了本地的 `overleaf/appendix.tex`，还不能贴）**：写好 "Simplified pose graph"；三个旧的 `[TODO]` 用第三轮的对照补上（不用 RANSAC 和权重、初始点云用输入位姿、修正后再做 Method A）。
  "修正后再联合优化"是唯一单独检验"修完固定还是继续优化"的实验：混合抖动 2°、3 cm，k3–k5，减去只修正 desk −0.07 dB（种子不同号）、office −2.11 dB（全部变差）。不是主实验，只放附录。
  Discussion 里 "Poses should be corrected before the mapping and not during it" 一段 12-23 晚已删：A 和 B 用的信息也不同，A 对 B 不能单独说明"先修"更好。附录 C 另加一段 "Smallest jitter that is corrected"。
- **Related Work 第三段**（在 Overleaf 上，不在我们的两个文件里）：最后关于 WP4 的一句只讲了"什么时候修"，已建议用户换成"两种不同的方法"的说法；等用户决定。
- **可以去掉、等用户决定**：`show`（18）和 `robust_plain`（18），报告里没有用到。

**12-24 10:10 补充：训练顺序改了（编排 v7）；报告以组员在 Overleaf 上的最新版为准，Method B 改成一个独立的方法来写**
- **顺序（规则 23.27，只改顺序，1104 行不变）**：报告正文要用的先训，只进附录的后训：`robust`（剩 6 次）→ `combined`（组合条件，95）→ `exposure`（不带增益的 Frozen，k6 和曝光 L3、L4，38）→ `levels`（L3、L4 的 Frozen 和 B，120）→ `followup`（23.18 的补跑）→ `a_levels`（Method A（H）在 L3、L4 的抖动上，36）→ 只进附录的：剩下的 TTO、`ablation`（84）、`show`（18）、`a_variants`（108）、`schedules`（72）、`robust_plain`（18，报告里没有用到）。
- **预计打完分的时间**：robust 12-24 10:45，combined 24 日午夜前后，exposure 25 日 04:30，levels 25 日 21:00，a_levels 26 日 02:30，全部约 12 月 28 日上午。
- **编排 v7**（`orch_20261224T094633_v7/`，09:55 起）：队列由它自己逐阶段启动，不再有单独的队列进程；日志 `orchestrator.log`、`queue_<阶段>.log`、`score_<阶段>.log`，每个阶段训完就打分、出表、拷进仓库（`tables copied (<阶段>)`）。"不放大"的判定在 `exposure` 之后，TTO 在 `ablation` 之前。
  **再死机时**：`code/resume_after_crash.sh orch_20261224T094633_v7 wp4v4p_bundle_20261223s`（先列出坏文件，加 `--go` 才清理并重启）。
- **报告的新流程：Overleaf 上的两个 .tex 是主文件**（用户 12-24 上午贴来组员大改过的 `wp4.tex`，要求先统一到这一版）：
  1. 用户贴来的原文放 `report_wp4/overleaf_base/`；要贴回去的版本是 `report_wp4/overleaf/{wp4,appendix}.tex`，**直接改这两个文件**；
  2. `report_wp4/build_report.py`（WSL，`r3dgs-sfw`）把表从分数填进 .tex，拷图，并生成阅读版 `wp4.html`（**不要手改 html**）；
  3. `report_wp4/check_numbers.py` 核对正文和附录里的全部数字（来源在 `report_numbers.json`）和 28 条定性说法，`--write` 把新数字写进 .tex；组员改了措辞的句子会报"not found"，要跟着改条目。
  旧的 `make_overleaf.py`（html 是主文件）移到 `old_versions/`。`make_results.py` 只剩图、表和数字的来源。
- **组员那版的结构**：`WP4-A: Exposure Correction`（方法、设置、结果）、`WP4-B: Robustness to Pose Errors`（问题、方法、设置、Results and Discussion 合成一节，按 RQ1 到 RQ3）、`Combined Degradations and Limitations`。正文没有表：`tab:wp4-rq1`、`tab:wp4-rq2` 移到附录新的一节 `sec:app-wp4-protocol`。新图 `wp4_results.pdf` 取代 `wp4_relative`、`wp4_levels`、`wp4_errors`，由组员的 `make_wp4_results.py` 画。
  **还缺，要向用户要**：组员那版的 `appendix.tex`、`make_wp4_results.py`、`wp4_results.pdf`。拿到之前 `overleaf/appendix.tex` 只是本地版本（那一节只有表），不要贴。
- **Method B 的写法（用户决定）**：当成一个独立的新方法，不写"Robust 加四处扩展"。四段：RGB-D 相对位姿、位姿图修抖动、回环修漂移、修不修的判断。Robust 只在附录的消融里出现，叫 simplified pose graph，在那里定义；附录 A.3 的一句也改成指向它。
- **对组员文字的改动只有五处**（四处带批注）：句子中间多出的空行；深度误差最低有一部分是深度损失本身的作用（Frozen+Depth 的结果，附录 E）；平移漂移 L4 在 office 上 B 和 ORB-SLAM3 的差在种子之间变号；18 段录像里有一半用来选过门槛；等 L3、L4 结果的一句标蓝。其余数字和说法与分数一致。
- **Method B 加深度损失**：用户决定不加（见最上面一条）。

**12-24 07:50 补充：H+E 打完分，报告里等它的蓝字已改**
- **H+E（只加对极损失）减 H**：中位数 fr1 / fr3 是 Clean +0.22 / +0.05，旋转 +0.04 / −0.18，平移 −0.01 / +0.14，混合 +0.26 / +0.35 dB，8 格里没有一格的三个种子同号；旋转误差在旋转 L5 上还有 2.7° / 1.4°（H 是 2.8° / 1.5°）。
  对极损失单独或加在深度损失上都没有稳定的作用，H+Depth+E 在抖动下的变化主要来自深度损失。规则 23.16 的 2 × 2 和交互见 `README_METHODS.md` §10.1。
- **报告**：附录 E 的 "Epipolar constraint" 改成结论，表 `tab:wp4-variants` 填满，表题里的蓝字删掉；Discussion 两处跟着改：RQ1 的 "Strong jitter" 写明主要是深度损失的作用（指向附录 E），
  RQ3 从"两种损失都减小旋转误差"改成"深度损失减小旋转误差，对极约束几乎不改变它"。`make_results.py` 加了一种数字 `ag`（几格里三个种子同号）。
  `overleaf/wp4.tex` 和 `overleaf/appendix.tex` 都变了，都要粘贴（03:22 那版已建议用户先别贴，等这一版一起贴）；图没有变。备份是 `old_versions/*.bak_before_he`。

**12-24 03:40 补充：Frozen+Depth 打完分，报告里等它的两处蓝字已改**
- 第二到第四阶段的 CPU 准备 01:32 全部完成。
- **Frozen+Depth（位姿固定、不修正，只加深度损失）比 Frozen**：24 对 PSNR 全部为正，中位数 fr1 / fr3：Clean +0.05 / +0.06，旋转 +0.82 / +1.61，平移 +0.24 / +0.82，混合 +1.39 / +1.47 dB；深度误差 24 对全部下降。
  两边都加深度损失时，优化位姿的作用（H+Depth 减 Frozen+Depth）只有 −5.62 / −6.50，+1.00 / −0.33，−0.13 / −0.06，+0.79 / −0.26 dB，LPIPS 在抖动下低 0.18–0.25。
  所以 Method A 加深度后的收益有一部分来自损失，不是来自更准的位姿。B 不用深度损失，抖动下仍比 Frozen+Depth 高 2.6–3.4 dB（这一条规则里没有计划，只报告）。
- **报告**：附录 E 新增一段 "Depth loss with fixed poses" 和表 `tab:wp4-variants`（六种损失组合，`make_results.py` 的 `table_variants`）；Discussion 的 "Further metrics" 最后一句改成结论。
  `overleaf/wp4.tex` 和 `overleaf/appendix.tex` 都变了（全文现在 15 页），都要粘贴；图没有变。备份是 `old_versions/*.bak_before_frozen_depth`。
- **B 对全部 222 个输入的判断已经算完**（`final_v23.json` 的 `jitter_decisions`）：L3 的抖动 18 / 18 原样返回，L4、L5 的抖动和含它们的组合全部修正；没有位姿误差的输入（Clean、曝光、模糊）全部原样返回；
  航向漂移 L3 只在 office 修正，L4、L5 都修正；平移漂移 L3 都不修，L4 修 2 / 6，L5 都修（office k4 被当成抖动）。所以 B 在 L3 抖动上的分数就是 Frozen 的分数。
- **没有做，用户 12-24 决定不加**：Method B 加深度损失（`e1h_depth`，没有这个配置）。Frozen+Depth 的结果说明它很可能降低 B 的深度误差，主表里 B 的这一项 8 格有 7 格不是最低；Clean 可以沿用 Frozen+Depth 的模型，只要训三种抖动 × 2 场景 × 3 种子 = 18 次，约 2.5 小时。要先写规则。

**12-24 01:10 补充：报告正文只留主实验，RQ1 到 RQ3 移到 Discussion；仓库里现在有结果表用到的全部记录**
- **每次打完分要做的**（按顺序，都在 WSL 里用 `r3dgs-sfw` 的 Python）：
  1. `code/collect_final_v23.py`，再 `code/checks/check_collected_v23.py`（几秒钟；只用仓库里的文件把结果表重新算一遍）；
  2. `report_wp4/figures/make_results.py`（图），`report_wp4/build_report.py`（表、阅读版），`report_wp4/check_numbers.py`（数字和说法），把等到的结果从蓝字改成正文；
  3. 更新 `README.md`、`README_METHODS.md` §10.1、`EXPERIMENTS.md`，提交推送，告诉用户要重新粘贴哪个 .tex。
- **仓库里有什么**：`outputs/final_v23/{runs,solve,logs}/`（318 个 run 的分数、位姿、设置、检查，Method B 的 222 次解算；说明见那里的 `README.md`），
  `report_wp4/`（五张图的 PDF 和 PNG、画图脚本、图里用到的渲染）。**报告正文不进 git**：仓库是公开的，正文有组员写的部分（`.gitignore` 里只放行图、脚本和数据）。
  模型、渲染图、训练日志太大，留在本机。
- **报告的结构（用户 12-24 定，已记进自动记忆）**：**正文只写主实验**，也就是正常的严格打分，外部对照 ORB-SLAM3 算在内；消融、帮助选机制的实验、探索性的实验都放附录，Setup 和 Discussion 也一样。
  - 正文：Setup、Results（Reconstruction Quality、Trajectory Accuracy）、曝光和模糊、Discussion（RQ1、RQ2、RQ3、和 ORB-SLAM3 的取舍、要求和耗时、核心问题的回答）、Limitations。
  - 附录 C 修不修的判断；D 优化评测位姿之后的分数（TTO，新表 `tab:wp4-opt`）；E 联合优化的进一步分析（误差互相抵消、训练后对齐、固定第一帧、步长、深度损失、对极约束）；
    F Method B 的消融（两张表、位姿图、三个 `[TODO]`）；G 其他实验（ORB-SLAM3 只用训练帧、模糊模型、图像噪声 `[TODO]`）。
  - **Results 只列测量结果，对 RQ 的解读都在 Discussion**（用户 12-24 定）。Results 用中性标题，不出现 RQ，也不写原因；Discussion 以 RQ1 到 RQ3 的原题作小标题，先用一两句直接回答，
    再分段写（不用条目，每段以粗体小标题加冒号开头）。RQ3 问的是"为什么"，在 Results 里不再单独成节，它的测量并进 Trajectory Accuracy 的 Method A 一段。
    标签 `sec:wp4-rq1` 到 `rq3` 现在指 Discussion 里的小节。三个 RQ 在 Overleaf 上原来只出现在 Results 的标题里，整份报告的 Introduction 也没有列。用户 01:05 决定放在 WP4 的 Experimental Setup 开头（一句话加三条，标黄，`make_overleaf.py` 的 `mark`）；先放过 Problem Formulation 末尾，后来移走，因为这三个问题是检验方法用的。
    Discussion 要提到所有设置过的条件、配置和指标，只有微弱优势或没有明显优势的也要说（混合抖动、平移漂移、SSIM、LPIPS、深度误差）；Results 只写值得注意的。
    用户接受 Discussion 因此变长（约 965 词，其中标题约 40 词；Results 少了约 340 词）。
  - 不直接写"推荐 Method B"。写它在准确的输入上没有负效果，因此在轻微抖动下也可能更好；这是推测，L3、L4 打分后核对（蓝字）。
  - 用户要突出 B 的三个优势：需要的帧少、准确的输入不受损、位姿准。TTO 之后 A 和 ORB-SLAM3 的分数多半比 B 高，
    所以 B 的优势写成"地图放在对的位置"，不能写成"画质更好"。
  - "先修位姿再建图"这一条没有写：A 和 B 用的信息也不同，没有单独证明"先修"更好。唯一的直接比较是第三轮的旧实验（Robust 之后再联合优化，混合抖动 desk −0.07、office −2.11 dB），
    可以用来填附录 F 的 "Robust followed by Method A"。
  - `overleaf/wp4.tex` 和 `overleaf/appendix.tex` 都变了，**都要重新粘贴**；图没有变。html 里新改的字是紫的，等用户说了再变黑。
  - **Overleaf 的状态（用户 00:58 贴了整份报告的 PDF 文字，存在本地 `report_wp4/overleaf_base/report_2026-12-24.txt`，不进 git）**：WP4 是我们 00:27 那一版，逐句比对过，组员没有改；
    附录还是只有判断那一节的旧版，所以有 "Appendix ??"；`new_reference.bib` 的一条还没加，ORB-SLAM3 显示 [?]。底稿 `overleaf_base/*.tex` 不用换。
  - **全文里缺的定义**：混合抖动和平移漂移（随机游走）在 WP4 之前没有定义，航向漂移在前面叫 yaw drift；WP4 的 Setup 说场景、退化、训练和指标见 WP2 那一节，实际在 "Experimental Setup" 和 "Degradation Modeling"
    （后者的标签是 `sec:degradation`，前者的标签没见过）。定义已补进 WP4 的 Setup（标黄，用户同意）；**引用留到最后一起改（用户 12-24 决定，不要再催）**：① Setup 第一句指向 WP2 的那个引用，应指向 "Experimental Setup" 和 "Degradation Modeling" 两节，前者要先问到标签；② ORB-SLAM3 的 bib 条目（`overleaf/new_reference.bib`）。
  - html 的编号改成和整份报告一致：WP4 是第 8 节，表从 4 开始（`wp4.html` 末尾的 `SECTION`、`TABLE_START`、`EXTERNAL`）。
- **蓝字在等什么**（结果到了就改对应的几处）：
  - `robust`、不带曝光增益的对照：附录 F 的两张表和 "Extensions to Robust"。
  - 步长变体（L、S、D 各加 Depth+E）：没有标蓝，但附录 E 的 "Step size of the translation" 现在只有第二轮一个种子的结果，出来后换成新的。
  - 组合条件（1c、1d，约 26 日）："Beyond Pose" 的 "Pose error together with a photometric degradation"，Discussion 的 "Photometric degradations" 最后一句，Limitations 的 "Jitter together with drift"。
  - L3、L4（第二到第四阶段，约 28 日）："Size of the error"、图 4、表 2、曝光一条，Discussion 的 "Accurate input poses"，Limitations 的 "Dependence on loop closures"。
  - 耗时：训练全部结束、电脑空闲时重新量一次，Discussion 的 "Requirements and cost"。

**12-23 20:00 补充（之后补到 23:30）：Method B 已换成 23.24 的判断（规则 23.25，用户 18:14 决定）**
- **B 现在是解算模式和配置 `e1h`**，代码包 **`wp4v4p_bundle_20261223s`**；"两者都修"是 `e1hqs`。修正不变，只换"修不修"：不看固定阈值，看没用过的回环是否明显更一致。
  表格脚本里 B = `e1h`；`e1s`（固定阈值）只保留已训练的，作消融。
- **核对全部通过**（规则 23.25 末尾；`outputs/diagnostics/check_e1h_v23.json`）。训练总量没有增加：1a 不重训，第二阶段少 4 个。
- **变了的数字**：只有平移漂移 L4，B 比 Frozen 的中位数 desk 仍是 +0.89 dB，office 从 +0.56 变成 0 dB，判定从"成立"变成"保持"；B 比 ORB-SLAM3 从 +5.00 / −0.43 变成 +4.56 / −0.57 dB（仍是未定）。office k5 差 0.7 个百分点没过门槛（固定阈值修它得到过 +2.57 dB），不为此调整。
- **H+Depth+E 重训完成**（18:15 打分，24 / 24，深度单位已改正）：B 比它高 Clean +5.17 / +6.41，旋转 +1.85 / +3.83，位置 +2.89 / +3.55，混合 +2.08 / +2.28 dB，都成立。
- **H+Depth 完成**（23:30 打分，24 / 24）：B 比它高 Clean +5.58 / +6.39，旋转 +1.85 / +4.14，位置 +3.12 / +3.39，混合 +2.23 / +2.77 dB，都成立，k6 同向。深度损失单独的作用（H+Depth 减 H）：desk +0.35 / +1.25 / +0.77 / +1.01 dB（Clean、旋转、位置、混合），office −0.76 / −0.62 / −0.19 / +1.09 dB；深度误差 24 对全部下降，抖动下的旋转误差 18 对全部下降，相机中心没有变好。再加对极（H+Depth+E 减 H+Depth）只有 −0.24 到 +0.44 dB，方向不定。写在报告附录 E（Depth loss、Epipolar constraint 两条）；只加对极（`nf_e`）和固定位姿加深度（`frozen_depth`）还没有，报告里是蓝字。下一批是 `frozen_depth`。
- **剩余 GPU 时间**（19:29 数的）：约 105 小时，不停机约 12 月 28 日上午跑完；23.18 的补做另加最多 12 小时；测试集打分约 5 小时。
- **队列和编排 v6**（已被 v7 取代，见最上面一条；`orch_20261223T195238_v6/`，19:57 起）：队列 `1a,1b,1c,1d`，仍写 `queue_1bcd.log`；编排写 `orchestrator.log`。1a 只是为了核对 `e1h` 的行，不会真的训练。
- **23:30 放进 Overleaf：两个 .tex 直接粘贴，图单独一个文件夹（做法没有变，下面几条里的旧 .tex 都不再用）**：用户只想粘贴 `wp4.tex` 和 `appendix.tex`，不要别的 .tex，所以七个表都写在这两个文件里，主文件不用改。
  - `report_wp4/overleaf/wp4.tex` 和 `report_wp4/overleaf/appendix.tex`：全选复制，覆盖 Overleaf 上的同名文件。
  - `report_wp4/overleaf/wp4_figures/`（5 张 PDF）：图不能粘贴，整个文件夹传到项目最外层，图变了才重传。放在 `figures/`、`figures/wp4_figures/` 或直接放最外层也找得到；还没传时显示一个提示框，不报错（`\wpfigure`）。
  - `report_wp4/overleaf/new_reference.bib`：ORB-SLAM3 一条文献，加进组里的 .bib 一次。
  - 由 `report_wp4/make_overleaf.py` 生成：组员写的部分取自 `report_wp4/overleaf_base/{wp4,appendix}.tex`（用户 2026-12-23 22:40 左右贴来的原文；23:24 又贴了一次，逐行相同，组员没有改过），Method B、Setup 到 Limitations 和附录 C 到 G 取自 `wp4.html`。
  - **再次粘贴前**先要 Overleaf 上当前的两份 .tex，和 `overleaf_base/` 比较；组员改过就先换掉底稿再生成，否则会盖掉他们的改动。
  - 颜色（23:19 改）：**蓝字只标还没定、等结果的**。改了 Overleaf 上已有句子的地方用组员的批注格式：删的红字加删除线（`\mbcut`），加的黄底（`\mbnew`，要 `soul` 包），在 Method A、Setup、附录 A.3 和 B。Method B、Results 到 Limitations、附录 C 到 G 是整段替换，不加批注（用户说 Method B 直接替换就行）。定稿时把 `wp4.tex` 开头的 `\wpdrafttrue` 改成 `\wpdraftfalse`：所有修改按接受处理，红蓝变黑，绿字消失。
  - **门槛和 k6**：Setup 的 "Repeats and decision rule" 补回一句，说明"修不修"的判断和两个门槛用了三个种子（包括 k6）、在另外 9 条录像上检验过（html 里是紫字）。20:44 那版有这句，21:30 精简时误删。规则 23.25 要求报告写明这一点，不要再删。
  - 三处和实验不一致的地方已按实际实验改好：外部对照写 ORB-SLAM3；Method A 写两个损失可以单独加也可以都加、主比较是 H 和 H+Depth+E；Additional metrics 用 dB。附录 A.3 改一句，B 改三句。改动清单已告诉用户，由用户转告组员。其中 Open3D 和挽回比例两句是我们 12 月 21 日的旧稿，不是组员写的。
  - 核对：双栏 IEEEtran 测试文档里八种情况（两个 .tex 在最外层或 `sections/`，图在上面四个位置或还没传，没加新文献，关颜色）都能编译，没有断掉的引用。全部接受批注后与 html 逐词一致，六个表 611 格逐格一致，全部拒绝后与 Overleaf 上的原文逐字一致（生成时会检查 Setup）。真正的主文件没有见过。
  - 旧的 `wp4.tex`、`wp4_method_b_for_overleaf.tex`、`wp4_appendix_decision_for_overleaf.tex`、`html2tex.py` 移到 `report_wp4/old_versions/`。
- **报告已换成新的 B**（20:30，用户同意）。用户 20:00 贴了 Overleaf 上当前的整节 WP4，组员改过问题陈述（加了 Problem 3）、Method A、Method B 的结构（"Robust pose graph optimisation" 加 "Extensions to Robust"）和曝光一节，所以以那版为底：
  - `report_wp4/wp4.tex` = 贴来的版本 + Method B 的新判断（公式 `eq:wp4-decision` 取代 `eq:wp4-jitter`）+ "Repeats and decision rule" 里一句话写明判断用哪些数据设计、在哪些录像上检验（21:00 用户要求按论文写，不写"先用了什么、后来换成什么"）；`wp4_method_b_for_overleaf.tex` 只含这两段，方便贴。WSL 里 `pdflatex` 能编译（20:00 用 apt 装了 texlive）。
  - `wp4.html` 的方法部分同步了组员的文字；所有依赖 B 的数字、表、图改用 `e1h`；补了 H+Depth+E 的结果和 "Deciding whether to correct" 一段消融（20:50 用户觉得原标题 "Decision by unused loop closures" 不好，改成这个；没有叫 "threshold"，因为 25 %、15 % 是固定的，按录像算的是改善幅度）；Limitations 写明没有回环就不修、约 1 cm / 0.5° 以下认不出、只在一种传感器的手持静态室内录像上验证过。
  - **21:30 按用户意见精简**：ORB-SLAM3 只剩一段设置和一段结果；"修不修"按普通方法介绍，消融那段、表里那一组和 9 条录像的句子都从正文删掉，放进新的附录 C（`wp4_appendix_decision_for_overleaf.tex`，表由 `make_results.py` 的 `table_decision` 生成）；H+Depth+E 在 RQ1 只留一句。备份 `.bak_before_2130`。
  - 备份：`wp4.html`、`make_results.py`、`make_wp4_pipeline.py` 的 `.bak_before_e1h`。
- **2026-12-23 约 21:11 整机死机**（用户重启，21:14 开机）。当时在给 H+Depth 打分。没有蓝屏、转储、硬件报错、磁盘报错或内存耗尽的记录，原因没有查明。死机前约半分钟写的 10 个打分文件变成 0 字节，已删掉并重新算过；训练好的模型完好。
  - **再死机时**：命令见最上面一条（编排文件夹现在是 v7），之前先开一个 `wsl -e sleep infinity`。
  - NVIDIA 驱动 621.14（2026-11-07 装）的 `NVDisplay.Container.exe` 开机后约 9 分钟内写了约 9 GB，之后几乎停止（21:29 实测 0.01 MB/s），不是持续写盘。驱动是否导致死机没有证据；系统日志里 7 条 NVIDIA 报错都在装它之后。换驱动要用户决定，换后先用 `score_v23.sh <bundle> p_check` 核对分数能否逐位重现。

**17:05 补充：不用固定阈值的判断，在另外 9 条录像上通过了检验**
- **规则 23.24**（方法、9 条序列、标准在 16:18 提交，之后才下载；只检验一次）：准确位姿原样返回 9 / 9 条（7 条有回环可检查），固定阈值在同样 9 条上是 5 / 9，两次合计 9 / 18。
  有回环的 7 条上 L5 抖动 63 / 63 改善；L5 航向漂移 15 / 27（固定阈值 12），L4 6 / 27（固定阈值 12）；变坏 3 / 432（固定阈值 20）。
- **限制**：回环少于 10 个就不修（coke、large_cabinet、cabinet）；朝向误差 0.6° 以下的航向漂移查不出来；平移漂移偶尔改坏；只在 TUM 三台相机手持拍的室内静态场景上验证过。
- （18:14 起完整实验改用这个判断，见上。）desk、office 已解的 140 个输入 134 个判断相同；不同的 6 个：平移漂移 L4 四个（新判断不修，已有 Frozen 的训练），fr1 旋转 0.439° 组合 k5 两个（还没训练）。
- **门槛的起点**（`scripts/diag_between_levels.py`，事后）：新判断中位数在 L3.6（约 0.5°、1 cm），desk、office 上刚好没认出时最多损失 2.35 dB（插值，没有在 L3.5 训练过），其中修正最多救回 0.2–0.8 dB。已训练的 B 共 60 个输入，56 个两种判断相同，不同的是平移漂移 L4 四个。
- **把 B 正式换成新判断的代价**（`scripts/diag_same_decision.py`，事后）：33 个条件算了 180 个输入，171 个判断相同。不用重训；office 平移漂移 L4 从 +0.56 dB 变成 0，其余中位数不变；第二阶段少训 4 个。用户 17:59 决定不换，**18:14 改为换**。L5 上两者基本一样（desk、office 含 L5 的 90 个输入 89 个判断相同）。
- **报告当时没有动**（20:30 已改，见上）。换报告时的写法：主方法用新判断；写明原来的固定阈值是在 desk、office 上定的，在 18 条新录像上只有 9 条不误动，所以换成用回环检查，后者在没参与设计的 9 条上 9 / 9；换的时候已经看过验证集分数，测试集没有打过分。
- **认得出有没有抖动吗**（用户问的，17:38 整理；数字由 `scripts/diag_heldout_details.py` 打印）：有回环的 7 条上，L4、L5 抖动认出 125 / 126，没有抖动的 147 个输入误报 0；固定阈值 117 / 126，误报 65。
  L3（约 0.24°、0.4 cm）一个也认不出，信号和没有抖动时重叠，而且硬修也没有变好（0.24 → 0.25°，0.39 → 0.39 cm）。
- **门槛调低能不能认出 L2、L3**（用户问；`scripts/diag_lower_limits.py`，事后）：不能。门槛 5 % 时 L2 报 60 %，没有抖动的也报 54 %。硬修 L2 会从 0.11°、0.16 cm 变成 0.16°、0.41 cm，L3 也略变差，L4 起才变好。
- **低档时 B 会不会不如别的方法**：B 在 L3 基本等于不修（单独条件的 L3 共 30 个输入，固定阈值只修 5 个：office 航向漂移 3 个，desk k5 的旋转 2 个）。WP2 的验证集（aligned）上，L3 不修的图比 nerfstudio 相机优化器（`so3`）高：desk 旋转 21.61 / 19.24、位置 22.01 / 19.16、航向 21.79 / 18.86；office 22.74 / 21.75、22.58 / 21.95、23.20 / 22.02。
  到 L4，联合优化在 6 项里赢 3 项（desk 旋转 17.90 / 19.46，office 旋转 19.42 / 21.66、位置 19.73 / 21.90），而 L4 正是 B 开始修的地方。这个分数已先把训练相机整体刚性对齐。TTO 之后的比较不同：Clean 上 A 已比 B 高 2.2 / 1.3 dB，L3 还没有测（第二、四阶段）。
- 下载的 9 个压缩包在 WSL 的 `~/wp4v4p/thr_heldout/dl/`（7.9 GB，`threshold_heldout_run.sh fetch` 可重新下载）。

**15:49 补充：用训练图片自己决定修不修（用户的想法，事后探索，等用户决定）**
- **报告**：用户要求先把 23.22 的描写全部移除，`report_wp4/wp4.html` 已恢复到加入之前的文字；带那一节的版本留在 `wp4.html.with_new_recordings_1521`。
  规则 23.22 规定结果要写进 Limitations，所以最终稿必须以某种形式报告固定阈值的 4 / 9。
- **固定阈值的来历**：抖动比值 4、回环 10 条是手定的（desk、office 上没有抖动时比值 1.8–2.7，L5 抖动 12.3–45.6，4 落在中间；换录像后准确位姿的比值是 0.6–10.2）；航向 0.5° 来自 TUM 论文的方向精度和种子 k3；平移 1.40 cm 是 k3 上最大拟合值的 1.5 倍。全部来自 desk 和 office。
- **新的判断**（`scripts/diag_adaptive_checks*.py`，EXPERIMENTS 的 `diag-adaptive-checks`）：先算出修正，再看没参加计算的回环是否更一致。抖动 ≥ 25 %、漂移 ≥ 15 % 才接受。
  9 条新序列的准确位姿 9 / 9 原样返回；desk、office 已解的 140 个输入 134 个判断相同，其余 6 个不需要重训（4 个变成不修，已有 Frozen；2 个还没训练）。
- **没有解决的**：仍有 25 %、15 % 两个手定的比例；选"只修旋转"还是"旋转加平移"仍用 1.40 cm（改成由回环选，要重训 4 个，而且新序列上不更好）；
  没有回环就不修（cabinet 的抖动不再修）；fr3 structure 的回环本身有约 1.8° / 5 cm 的偏差，它的航向漂移查不出来；平移漂移仍可能改坏（9 / 432）。
- **下一步**：已做完，见上面 17:05 的补充。

**15:20 补充：阈值的独立检验做完**
- **规则 23.22（结果不好，如实报告）**：9 条没用过的 TUM 序列，准确位姿原样返回的只有 4 条；4 条改动不超过 0.3 cm / 0.3°，fr2 dishes 改动 1.9 cm / 0.7°。
  L5 抖动 81 / 81 改善，L5 航向漂移 18 / 27。**阈值不改**（改了，这 9 条就不再是独立的检验）。原因（事后）：抖动判断没有绝对下限、不检查边够不够多；
  漂移判断只数回环条数；fr2 的深度偏大 4 %，改正后结果不变；图像与动捕有 8–18 ms 的时间差。
- **规则 23.23**：ORB-SLAM3 在 office 上误用了 desk 的虚拟双目基线（7.7 对 7.5 cm），两种值各跑 6 次，没有影响，训练保留。
- **报告**：当时新增了一节 "Method B on New Recordings"（表由 `make_results.py` 的 `table_recordings` 生成）；15:29 按用户要求移除，见上。
- **用户 12-23 决定**：不补 "Method A 在漂移上" 的 12 次训练；报告里引用第二、三轮的旧结果（A 在航向漂移 L4 上比不修正还低 1.7–3.2 dB）。
- 下载的 9 个压缩包在 WSL 的 `~/wp4v4p/thr_new/dl/`（约 10 GB，`threshold_new_scenes_download.sh` 可重新下载）。

**11:20 补充：报告初稿、提前的 TTO、有空再做的事**
- **报告**：`report_wp4/wp4.html` 的 Results、Discussion、Limitations 已重写（本地，git 忽略）。表、图和正文里的数由
  `report_wp4/figures/make_results.py` 从 `outputs/final_v23/final_v23.json` 生成，每次打完分后在 WSL 用 `r3dgs-sfw` 的 Python 重跑一遍；
  没有的数据是虚线占位和蓝色"–"。用户平时看 html（单栏）；转成 Overleaf 双栏用 `make_overleaf.py`（见最上面 23:30 一条）。
- **提前跑 TTO**（规则 23.6、23.20 的清单，126 个已训完的模型，与训练同时跑，不暂停队列）：脚本和日志 `outputs/final_v23/tto_early.{sh,log}`，
  结果在 `outputs/final_v23/tto/`，编排第一阶段末尾的 TTO 会跳过已有的。**头三个结果（fr1 旋转 L5 k6，PSNR 前 → 后）**：
  A 13.80 → 24.52，ORB-SLAM3 13.22 → 24.10，B 16.50 → 23.19，消除错位后 A 和 ORB-SLAM3 都高于 B。出齐后要改报告的主线：
  给定位姿的 PSNR（地图放得准不准）和 TTO 后的 PSNR（地图本身的画质）并列写。
- **今天的事后诊断**（只解释，不改方法；`outputs/diagnostics/`，EXPERIMENTS 有行）：
  - A 的旋转、平移误差在图像上互相抵消，所以画面清楚但错位、深度弯曲（`diag_relative_px.py`）。
  - ORB-SLAM3 只给训练帧时，fr3 只跟住 26 / 66 / 26 %，fr1 约 85 %（`diag_orb_train_only.sh`）；它在 fr1 上的 12 cm、8.5° 主要来自插值的 32 帧。
  - 外部里程计加回环的位姿图（RTAB-Map 的做法，即 B6）把任何输入都拉到 2–5 cm；只有平移漂移 L5 上位置误差比 B 小
    （2.3 / 5.4 对 6.7 / 13.4 cm），旋转仍比 B 差（`diag_odometry_graph.py`）。
- **有空再做**（用户 12-23 定：先写报告，这些往后放；每项开跑前先写规则，结果好坏都报告）：
  1. **RTAB-Map 对照**：能直接收外部位姿，和 B 输入完全相同。没有现成的包，要从源码编译，再写一小段程序调用 `Rtabmap::process(数据, 里程计位姿)`；
     默认相信相邻帧的输入位姿，`RGBD/NeighborLinkRefining` 打开后改用图像配准。先只比轨迹（CPU），哪个条件有竞争力再为它训练（全做是 36 次，约 5 小时）。
  2. **真实里程计误差**：用真实里程计（或 RGB-D 里程计算出来的轨迹）代替模拟误差，比较 Frozen、A、B，约 18 次训练、3 小时。12-24 下午只比了轨迹（规则 23.29，B 不适用，标准位姿图更好）；训练建议不做，等用户决定。
  3. ~~A 加全局对齐~~：不用重训，把已有的 A 用打分程序的 S 分支重新打分（只报告），补上旧草稿里的那一行。12-24 看过，不做（原因见 16:50 的补充）。
  4. **大的不规则漂移**（真实里程计也属于这一种，见 23.29）：B 的漂移模型只有 6 个参数，平移漂移 L5 修不动；位姿图是候选。方法不在这次实验里改，写进 Limitations 和 Future Work。12-24 在轨迹上试过用 Method B 的判断管位姿图（规则 23.30，部分能用）。
  0. ~~阈值的独立检验~~：12-23 已做完，见上面 15:20 的补充。
  6. ~~给旧阈值加下限~~：不够用。fr3 structure 的准确位姿仍会被漂移修正改动 2.0 cm / 0.80°。改用上面 15:49 的做法。
  5. **耗时**：现在的 CPU 耗时是和训练同时测的，偏大；最后空闲时单独测一次，脚本已备好（`scripts/final_times.sh`）。Open3D 备选不再需要。

**10:35 补充：深度损失的单位错了，相关训练作废重训（规则 23.21）**
- **发现**：整理报告主表时看到带深度损失的 run 深度误差 4.5–7.6 m（H 只有 0.08–0.7 m）。`v3/train_v3.py` 漏传 `--depth-unit-scale-factor 1/5000`
  （`wp2/train.py` 一直有传），用了 Nerfstudio 的默认值 1/1000，深度监督的目标是真实深度的 5 倍。
- **处理**：代码包 **r**（与 q 只差 `train_v3.py` 和一个新单元测试）。作废的 46 个 run（`nf_depth_e` 24、`nf_depth` 22）连同 P 记录移到
  `~/wp4v4p/attempts/final_v23/depth_unit_23_21/`，全部重训。Frozen、B、H、外部对照等不读深度损失，不受影响。
- **检查**：32 / 32 单元测试；q 与 r 的训练命令，24 个配置逐字相同，6 个读深度的只多单位这一项；渲染深度与传感器深度之比
  （`code/checks/check_depth_unit.py`）：作废的 run 5.1，修好的冒烟训练 1.00 和 0.98，H 0.95，Frozen 0.98。
- **编排 v5**（`orch_20261223T102852_v5/`）用代码包 r 从头走一遍；队列仍是 `1b,1c,1d`，仍写 `queue_1bcd.log`。修代码期间先训了几次 1c。
  出表时自动列出深度误差超过 1.5 m 的 run。多出约 7 小时训练，全部训练预计 12-28 晚到 12-29。
- **教训**：冒烟检查不能只看"损失非零"，要拿数值和已知的真实量比一次（单位、量级）。

**09:50 补充：F 盘写满，实验停了约 70 分钟，已恢复**
- **经过**：WSL 的虚拟磁盘在 `F:\WSL\Ubuntu\Ubuntu.vhdx`。08:30 F 盘写满，WSL 里所有读写报 I/O 错误，训练队列和编排都停了。用户让删了
  `F:\Game`、`F:\Games` 里的几个游戏，腾出 277 GB；09:40 重启 WSL，ext4 日志恢复正常，328 个 run 的记录都可读。
- **恢复**：09:41 从副本 `orch_20261223T094120_v4/` 重启训练队列（`1b,1c,1d`，仍写 `queue_1bcd.log`）和**编排 v4**。被打断的一次
  （`fr1_pose_trans_7p46cm_k6_nf_depth`）移到 `attempts` 后重训（23.4 允许的操作原因）。编排从头走一遍，做过的步骤会自动跳过。
- **磁盘检查**（v4 新增）：F 盘低于 30 GB 时写 `PAUSE_DISK`，队列在两次训练之间暂停，`orchestrator.log` 有 `DISK GUARD` 行；回到 50 GB 自动放行。
- **清缓存**：每个 run 原来占约 620 MB，其中 400 MB 是沙箱放进去的 `.cache`（AlexNet 权重副本、显卡着色器缓存），训练后没有代码读它。
  `code/trim_run_caches.py --loop 30`（副本和日志在 `outputs/final_v23/trim/`）只清已成功结束的 run，模型、记录、访问日志、分数都不动；
  WSL 占用 348 GB 降到 224 GB，之后每个 run 约 214 MB。
- **WSL 若再重启**，要重新启动四样：保活（`Start-Process wsl.exe -e sleep infinity`）、训练队列、编排、清缓存脚本。

**00:15 补充**
- 23.19 的核对和重算 23:59–00:09 完成：8 个 Frozen 的 P 逐位复现 8 / 8；79 条旧记录全部重算（B、外部对照在 Y 上测光，
  Method A 在训练结束时的位姿上测光）。B 比 Frozen 的中位数只变 0.00 到 +0.21 dB，判定一个都没变。新表已拷进仓库，README 已更新。
- **规则 23.20（事后，只报告）**：TTO 另给 Method A（H、H+Depth、H+Depth+E，Clean 和 L5 抖动）和外部对照（6 个条件）做。
  原因：Method A 训练时移动全部位姿，第二轮发现 H 的图像增益主要来自给评测视角做局部配准；ORB-SLAM3 的轨迹只做了一次刚体拟合。
- **编排换成 v3**（`orch_20261223T001217_v3/`，00:12 在等 `nf` 时换的，没有打断任何打分）：步骤同 v2，副本里的 `score_v23.py`
  带 23.20 的 TTO 清单；23.19 那一步检测到已做完就跳过。

**23:55 补充：P 的测光位姿修正（规则 23.19），编排换成 v2**
- **发现**：P 探针给训练视角测光时一律用训练包的 `X.npz`。Y 包（B、分析组、B3、Robust、外部流程）的 `X.npz` 存的是输入位姿，
  训练用的是 `Y.npz`；Method A 训练时还会移动位姿。所以这些配置的 P 一直是在错的位姿上测光（L5 上 X 与 Y 最多差 0.22 到 0.40）。
  Frozen、plain 不受影响。
- **规则 23.19（事后）**：探针改为在每个 run 的训练位姿上测光（Y 包用 `Y.npz`，带位姿优化的用 `delivery/cameras_final.npz`，其余照旧用
  `X.npz`）；判定用修正后的 P，旧值移到 `expoP_v1_input_poses/` 保留，表里另有一节列出修正前后的中位数和判定。
  23:48 的核对：两个 Frozen run 的 P 逐位不变，B 和 Method A 的 run 写明了新的测光位姿。
- **编排 v2**（`orch_20261222T235045_v2/`，日志仍是 `orchestrator.log`）：开头按 23.19 先核对 8 个 Frozen 的 P 逐位复现
  （`p_check_23_19.log`，不通过就停），再移走 79 条受影响的 P 记录（B 42、外部对照 36、Method A 1）并马上重算（`score_1a,1b`）。
  之后同 v1。接续链的外壳 23:50 已停（`chain_gpu3.log` 末行有记录），它的队列（1b、1c、1d）照常在训；
  队列结束后的第一阶段打分、TTO、出表由 v2 做，所以 TTO 用的是修正后的 P。
- 打分脚本另加了 `p_check --ref <outputs/expo_probe>`（8 个 Frozen 的 P 逐位复核）和 `migrate_p`（一次性移走旧记录）。

**23:40 补充（用户去睡了，让我自己跑、自己定）**
- **无人值守的编排**：`code/run_final_orchestrator.sh`，23:36 从副本 `~/wp4v4p/outputs/final_v23/orch_20261222T233637/` 启动，
  日志 `orchestrator.log`。它和接续链并行；接续链的队列照旧训 1b、1c、1d，结束后自己做第一阶段打分、TTO、出表。编排做三件事：
  1. 1b 每种配置训满 24 次就打一次中期分（官方打分加 P），出表，拷进仓库 `outputs/final_v23/`（日志 `score_1b_<配置>.log`）。
  2. 前三种配置（`nf`、`nf_depth_e`、`nf_depth`）打完后，以 nice 19 准备第二、三、四阶段（`chain_cpu5.log`、`prep_2.log` 等）。
     准备期间不打分，之后训完的配置等准备结束再打。
  3. 接续链结束后，按表里的"不放大"判定写补跑名单（规则 23.18，`noamp_followup.json`，`noamp.log`），有补跑就在后台准备
     （`chain_cpu6.log`）。然后依次开队列 `1b,1c,1d,2,2x`、再加 `3`、再加 `4`：带上前面的子阶段，操作失败留下的行会先补训。
     每段结束都打分（包括 TTO 的补漏）、出表、拷进仓库。测试集不在这里打。
- 这样 19:10 那段"手动做的"第 1、2、5 条由编排接手；第 3 条（轨迹误差）22:24 已修好；第 4 条（测试集打分）还要写。
- **规则 23.18**（写于 1c 的任何训练和分数之前）：
  - "不放大"测试没通过的组合，按表的判定自动补跑 L3、L4，位姿和光度同档；模糊 L3 取 WP2 第 3 档（fr1 0.00438 s，fr3 0.00486 s）。
  - 只跑 Frozen 和 B。
  - 组合包检查不过就不训练：`combo_check_2x/` 里每格一个标记，队列看到 ok 才训。
  - 子阶段 `2x` 排在第二阶段原有格子之后。
- **代码改动**（`final_v23.py`、`v23_spec.py`、`score_v23.py`）的验证：
  - 新驱动对现有 1044 行的计划与旧驱动逐字相同；
  - 新打分脚本重出的表与现在的中期表逐项相同；
  - 包检查在现有 L5 组合上 24 / 24 通过，故意配错的组合被拦下。
- **预计**：
  - `nf` 约 02:00 训完并打分，`nf_depth_e` 约 06:30，`nf_depth` 约 10:30；之后准备 2、3、4，约 5–7 小时，期间训练慢 30–40 %。
  - 1b 约 12-24 中午训完，1c、1d 约 12-25 下午，第一阶段打分加 TTO 约 12-25 晚上。
  - 第二阶段加补跑约 2 天，3、4 约 1 天，全部训练预计 12-28 前后结束。
- **新会话先看**：`orchestrator.log`、`chain_gpu3.log`、`queue_1bcd.log` 的最后几行；`prep_*.log`、`noamp.log` 里有没有 STOP。
- **还要手动做的**：
  - 测试集打分已写好（00:10）：`score_v23.sh <包> test --final`（先加 `--dry-run` 看清单）。它在有队列或准备在跑、或还有可训练的行时拒绝执行；每个 run 只评一次（官方打分写 `sealed_v3/`，P 写 `outputs/final_v23/expoP_test/`），表格是 `tables/final_v23_test.{json,md}`，判定仍以验证集为准。
    **评之前先核对**：`score_v23.sh <包> p_check --ref <仓库>/outputs/expo_probe`（8 个 Frozen run 的 P 逐位复现）。
  - 新的中期表摘要随时写进 README。
  - Open3D 要不要跑、外部对照的 TTO（事后，只报告），等主实验跑完再定。

**19:10 补充**
- **1a 完成**：102 次训练加 18 个沿用；16:48 打完分，P 逐位复现 8 / 8；中期表 `outputs/final_v23/final_v23.md`，摘要在 `README.md`。
- **正在跑**：接续链 `chain_20261222T170306_resume2`（`run_final_chain.sh gpu-resume q 1b,1c,1d -`，日志 `chain_gpu3.log`）。
  队列 `queue_1bcd.log`：1b 按配置依次（外部对照 → `nf` → `nf_depth_e` → `nf_depth` → `frozen_depth` → `nf_e` → `robust` →
  `nfL/nfS/nfD_depth_e`），然后 1c、1d。队列结束后接续链自己做第一阶段打分（1a–1d）、TTO、出表、拷进仓库。旧的 TTO 等待脚本已停。
  1c、1d 的准备都已完成（15:23、17:37）。19:08 时 1b 完成 15 个（外部对照 14 / 36），没有失败。
- **接下来手动做的**（按顺序）：
  1. 外部对照 36 次训完（约 22:00）后给它单独打一次中期分（`score_v23.sh q score --subs 1b`，只打已训完的），**打分时不要跑解算类准备**
     （P 探针在 CPU 超额订阅下会慢几十倍）；之后每种配置训完都这样打一次。
  2. 然后启动第二阶段的准备（`run_final_prep.sh q 2`，nice 19），再准备 3 和 4（4 只需要对极缓存标记）。
  3. 修 `score_v23.py table` 的轨迹误差（报 "training frame names differ from the reference"），重新出表。
  4. 写测试集打分（做法见下面 03:00 那段）。
  5. 第一阶段队列结束后核对接续链的打分和 TTO，再依次开 2、3、4 的队列（4 最后），最后测试集只评一次。
- **报告**：Methods 开头加了 A、B 对比的流程图（`report_wp4/figures/make_wp4_pipeline.py` → `wp4_pipeline.pdf`，本地、git 忽略；
  图注在 `wp4.html`），已放进上传文件夹。
- 今天用户定的：规则 23.13–23.17（外部对照 ORB-SLAM3、Method A 的变体和阶段 4）、1b 按配置排、流程图。

**16:50 补充（10:30 那段之后的变化）**
- 1a 的 95 次训练 15:35 全部完成；1a 打分在跑（旧链 `chain_20261222T025658` 的 `score_v23.sh m score --subs 1a` 进程，旧链外壳已停）。
  P 探针怕 CPU 超额订阅（多线程在别的重 CPU 任务旁会慢几十倍）：**打分和 TTO 时不要同时跑解算类的准备**。
- 接续链 `chain_20261222T164724_resume`（`run_final_chain.sh gpu-resume q`，日志 `chain_gpu2.log`）：等 1a 打分结束 → 低优先级启动 1b（对极缓存标记）
  和 1d 的准备（`chain_cpu4.log`）→ 中期表拷进仓库 → P 复核 → 用代码包 q 开 1b、1c、1d 的队列（`queue_1bcd.log`）→ 队列结束后第一阶段打分、TTO、出表。
  旧的 TTO 等待脚本已停，由接续链接管。
- **规则 23.16**（用户要求）：Method A 新增 5 个变体 H+E、H+Depth+E、L/S/D+Depth+E，在 Clean 和三种 L5 抖动上（120 次训练），进 1b 的队列。
  +E 用第二轮的对极损失和冻结的 λ；匹配缓存 `~/wp4v4p/outputs/epi_cache_v23/`（从训练包图像池构建，沙箱里，访问检查 PASS）。代码包 q。
  **待用户定**：Method A 在 L3、L4 上的范围（7 个变体全跑 / H 上 2 × 2 / 只跑 H 和 H+Depth+E；Frozen+Depth 要不要加）。定了以后写 23.16 的补充，
  行放进第二阶段。
- 1c 的组合条件打包问题已修（代码包 p），24 个组合包交叉核对全部通过。

**10:30 补充（下面 03:00 的内容有些已过时）**
- 完整实验的设计一览（场景、种子、档位、33 个条件、配置、判定、顺序）：`FINAL_EXPERIMENT_OVERVIEW.md`。
  ORB-SLAM3 六次运行的记录和覆盖率：`outputs/ext_v23/`。
- **外部流程（比较 2 的外部对照）定为 ORB-SLAM3，规则 23.13–23.15**，经过：
  - 03:31 ORB-SLAM3 在 fr1 k4 上跟丢一次、建第二张图又合并回去，CPU 链按 23.5 字面停下。
  - 23.13（用户同意）：开新图再合并是它的设计；每格只跑一次不重跑；轨迹取结束时最大那张地图（示例程序加了
    `SaveTrajectoryEuRoC`，库的 sha256 不变）。
  - 10:06 发现 fr1 k4 只覆盖 183 / 215 个训练帧（85.1 %，连续 2.9 s 跟丢；轨迹文件在跟丢期间重复写最后一行占位，
    所以行数 500 不等于有位姿的帧数）。23.14 按 95 % 门槛退回 Open3D；Open3D 0.20.0 的 `ScalableTSDFVolume` 提取不出表面，改用
    `wp2-replica-cpu` 环境的 0.19.0。
  - 23.15（用户要求先选一个）：选 ORB-SLAM3，取消 95 % 门槛，缺的帧按 23.5 插值，覆盖率写进报告，**低于 80 % 停下来问用户**。
    Open3D 等主实验跑完再定；6 次 Open3D 运行没跑完就停了（负载到 130），文件夹在 `~/wp4v4p/attempts/final_v23/`。
- **代码包 o**（= n + 外部流程两个封装；31/31 测试）。外部流程的准备用 o（`prep_1b_ext_orb.log`，副本
  `outputs/final_v23/chain_20261222T102542_ext_orb/`）：fr1 k4、fr3 k4 用已有运行，再跑 fr1、fr3 的 k5、k6，然后 36 个放置解算和
  Y 包；训练由 1b 的 GPU 队列接手。其余链仍用 m（解算和训练代码 m、n、o 相同）。
- CPU 链（`chain_cpu2.log`，副本 `outputs/final_v23/chain_20261222T092832/`）：1b 的 Robust 已完成，现在 1c，然后 1d；**nice 19**
  （负载曾到 80，训练从 8 分钟拖到 15 分钟）。
- 1a：10:12 时 55 次训练完成，还剩约 39 次；中期表预计 17:00 前后（GPU 链自动打分，拷到仓库 `outputs/final_v23/`）。
- 13:48：1c 的准备 10:01 曾停在打包（打包程序拒绝"图像退化加位姿改动"的组合），13:46 才发现；代码包 p 放开了这条限制，
  1c、1d 的准备用 p 重新启动（`chain_cpu3.log`，nice 19）；k4 的 8 个组合包交叉核对全部通过（`check_combo_pkgs_v23.py`）。
  **各条链要定时看**（`chain_cpu*.log`、`prep_*.log` 的最后几行），停了不会有人提醒。
- 坑：沙箱启动脚本的 `exec N>&-` 在 dash 下只认一位数描述符，启动沙箱前不能先 `import open3d`（会打开设备文件把描述符推到 14）；
  Open3D 0.20.0 的 `register_fragments.py` 多进程分支有 NameError；ORB-SLAM3 跟丢期间在轨迹文件里重复写最后一行占位，数位姿要数不同的时间戳。

- **规则第 23 节已写定**（提交 `7f235984`），另有 **23.12 补正**（plain 加曝光 L3、L4；`b3s_plain` 作为 `e1s_plain`）。
  用户 2026-12-22 改了两点并写进 23.8、23.9：**先跑最强档**；**每个小段跑完就在验证集上打中期分**（测试集仍最后只评一次）。
- **代码包 `wp4v4p_bundle_20261222l`**（= j + `methods.yaml` 新配置 + 第 23.3 节生成器扩展 + 访问检查修正；单元测试 26/26）。
  所有新训练、解算、打分都用 l。生成器已同步到 `~/wp2_local/scripts_v4p`（旧文件在 `scripts_v4p_bundle_j`）。
- **WSL 里正在跑**（`ps aux | grep -E "final_v23|run_final_prep"`）：
  - CPU：`run_final_prep.sh l 1a`（日志 `~/wp4v4p/outputs/final_v23/prep_1a.log`）：三个种子的 1a 条件、N 包、缓存，然后 `e1s` 解算（6 个并行）、
    逐格检查（`outputs/final_v23/cellcheck/`）、Y 包。
  - GPU：`final_v23.sh l train --subs 1a`（日志 `queue_1a.log`，逐次记录在 `final_v23_log.tsv`）：串行，哪格准备好就训练哪格；
    要用 GPU 时 `touch ~/wp4v4p/outputs/final_v23/PAUSE`（当前这次训练结束后停住），删掉文件就继续。
  - 两者都从 `outputs/final_v23/launch_<时间>/` 的副本运行，仓库里的脚本可以随便改。
- Windows 侧 `keep_awake.ps1`（最多 120 小时；停止文件 `F:\Temp\claude\s\068991146999\scratchpad\keep_awake_final_v23.stop`）；
  WSL 实例靠 `Start-Process wsl.exe -e sleep infinity` 保持（若 WSL 重启，后台任务会没，需重新启动 1a 的两个脚本，它们会跳过已完成的部分）。
- **已完成的检查**：`check_e1s_k45` 36/36 通过（23.10 第 2 条）；生成器自检全部通过（`outputs/gen_v23_selftest/`）；`drift_trans` 定标
  fr1 L3 0.461、L5 8.37 cm，fr3 L3 0.762、L5 13.6 cm（`outputs/drift_trans_v23/`）；A+D、Frozen+D 冒烟通过（深度损失非零）；
  P 在 bundle l 上复现 fr1 Clean k4 Frozen（逐位），**其余 7 个 k4、k5 Frozen 还没复核**（CPU 太忙时探针慢 30 倍，见 §7）。
- **03:00 之后加的**：代码包 **m**（= l + 外部流程；1a 之后的所有阶段用 m）。外部流程（ORB-SLAM3，沙箱、访问检查 PASS）已经跑通（EXPERIMENTS `ext-pipeline-test`）。
  无人值守的接续已启动：`chain_cpu.log`（1a 准备结束 → 1b、1c、1d 的准备）、`chain_gpu.log`（1a 队列结束 → 1a 打分和中期表
  `outputs/final_v23/final_v23.md` 拷回仓库 → P 复核 → 1b、1c、1d 的队列）、`trajwait.log`（CPU 接续结束 → `traj` 的准备）。
  TTO 脚本 `scripts/tto_v23.py` 已冒烟，正式运行（第一阶段的 Frozen 和 B，6 个条件 × 2 场景 × 3 种子）还没排进去，要在 1d 前后暂停队列跑。
- **03:20 的状态**：1a 的 k4 解算和逐格检查完成（14 个 Y 包），k5、k6 在解算；GPU 队列在训练 k4 的 Frozen（每次约 8.5 分钟）。
  1a 约 94 次训练，预计 12-22 16:00 左右训完，GPU 接续随后打分并把中期表拷到仓库 `outputs/final_v23/final_v23.md`。
  CPU 阶段的观察（不是分数）：fr3 `drift_trans` L5（13.6 cm 随机游走）被抖动判断判为有抖动，走了 B3s 分支；按 23.7 第 8 条报告，不改方法。
  `score_v23.py` 的轨迹误差读 `delivery/cameras_final.npz`（训练结束时的位姿），所以 A、A+D 计的是优化后的位姿。
  **测试集打分还没写**：`scripts/expo_metering_probe.py` 和 `score_v23.py` 只做验证集；`heldout.npz` 里有 `G_test`、`names_test`，
  给探针加 `--split test`（默认 val，验证集行为不变）和 `score_v23.py test` 即可，放到全部训练完之后。
- **还要做的（按顺序）**：① 复核其余 7 个 P（暂停队列，CPU 空一些时）；② 1a 训练完后 `bash code/score_v23.sh <包> score --subs 1a`、
  `... table`，把 `outputs/final_v23/tables/` 拷回仓库，给用户看中期结果；③ 外部流程（ORB-SLAM3，依赖已用 `wsl -u root` 装好；
  用户允许以后缺包自己用 `wsl -u root` 装）；④ 文献协议的 TTO（ATE 已在 `score_v23.py`）；⑤ 计时汇总；⑥ `b3`、`robust` 带增益配置的核对；
  ⑦ 1a 之后依次 `run_final_prep.sh <包> 1b|1c|1d|2|3` 和 `final_v23.sh <包> train --subs ...`（1b 的 `ext` 行还没进 `plan_rows`）；
  ⑧ 轨迹层面的错开 3 × 3（`v23_spec.TRAJ_ONLY`，只解算不训练）。
- **用户看不到对话中途消息里的代码块**：要用户运行的命令写成行内文字，或做成可双击的 `.cmd` 文件。

## 1. 目标、截止、用户的工作方式

- VAMR 课程项目 "Degradation-Aware 3DGS for Robotic Mapping"，**2027-01-04 23:59（苏黎世时间）** 发邮件交给 Rong Zou 和
  Roberto Pellerito。任务书要求处理的干扰：位姿误差（逐帧抖动和累积漂移）、曝光变化、运动模糊；WP4 要"一种轻量校正，评估效果和计算代价"。
- **回复用中文**（代码、路径、术语可保留英文）。
- **认同的建议直接做**；不认同的、或用户某个决定理由不成立的，拿出来讨论。不要逐条等批准。
- **用户定的规矩**："判定规则必须在看数据之前写进 FROZEN_RULES_v4_pose.md；方法内部的任何条件都不能读参考位姿；事后的探索要标明'事后'。"
- 报告草稿的写法见 §6；**报告里结果用 dB，不用百分比**（PSNR 是对数刻度）。

## 2. 现状：最终方法已定

**最终方法**（规则第 18.5、20.1、21.2 节；方法部分的写法见报告草稿 4.2.2、4.2.3）：
- **Method B**：先做抖动判断（输入与"只用图像的解"在相邻帧残差中位数之比，平移、旋转分开，> 4 判为有抖动）。
  - 有抖动：**B3s**，即重投影细化的 RGB-D 边加位姿图；先验拆成相机中心和朝向两项（L2），判为干净的分量锁在输入
    （1 mm / 0.05°），有抖动的分量按 SURE 选先验强度。
  - 没有抖动、且回环 ≥ 10 条：**C1g**，即用边和回环拟合旋转漂移 ω（随归一化路程增长）和恒定平移漂移率 v；
    ‖v‖ ≥ 1.40 cm 用联合修正，否则 |ω| ≥ 0.5° 只修旋转，否则原样返回。
  - 抖动和漂移同时出现：**只修抖动**（局限）。两步版 `e1q`（第 20.1 节，纯抖动上 fr1 −0.235、fr3 −0.244 dB）和
    回环交叉验证（第 22.1 节，6/7 次误触发被确认）都没通过。
- **曝光**：每帧线性增益（平均对数增益的惩罚）训练；评测视角的增益用渲染测光 P 预测（第 13、15 节）。
- **运动模糊**：不处理（第一轮测过模糊模型：模糊在 WP2 档位上几乎不降 PSNR，模型让训练时间翻倍）。
- **尺度漂移**：WP4 不处理（用户 2026-12-21 决定；用什么退化、为什么，由 WP2 写）。

**中期效果**（k4、k5 平均，验证集，fr1 / fr3；PSNR 增益相对不修正，单位 dB；都是看过 k4、k5 后才定的，算事后、中期）：

| 退化 | 不修正的损失 | 修回 | 修完的轨迹（不对齐） |
|---|---|---|---|
| 旋转抖动 L5 | 9.91 / 8.89 | +4.04 / +4.53（B3s） | 位置 0，旋转 1.4–1.5° / 0.7–0.8° |
| 平移抖动 L5 | 7.07 / 8.34 | +3.26 / +4.08 | 1.9 / 2.1–2.6 cm |
| 混合抖动（2° + 3 cm） | 5.61 / 6.44 | +2.38 / +2.86 | 1.3–1.4 / 1.1–1.2 cm |
| 航向漂移 L4 | 3.62 / 5.28 | +3.33 / +4.18（E1-dz = C1g 的旋转分支） | 0.18 / 0.66 cm |
| 平移漂移 L4（`drift_trans`） | 5.74 / 6.43 | +0.71 / +1.54（C1g） | 1.65–1.96 / 2.01–2.54 cm |
| 曝光 L5 | 2.25 / 3.87 | 约 +0.97 / +2.28（增益 + P 对 plain） | — |

- 剩下的损失基本是 RGB-D 的误差下限：只用 RGB-D 重新估计位姿（Robust 在 Clean 上）比动捕位姿低 4.00 / 3.09 dB；
  fr1 Clean 上只用 RGB-D 的轨迹有 1.9 cm 误差，约 85 % 找不到原因（`research_notes/误差地板诊断/`）。
- 抖动 + 漂移只修抖动时多出的误差、只修漂移的结果：`outputs/drift_only_diag/`（事后诊断，只作分析）。

## 3. 下一步：完整实验（设计已由用户全部确认，2026-12-21/22）

先把下面的设计和判定写成规则 **第 23 节** 并提交（"冻结"），之后才生成新条件、看新分数。用户说冻结与否"无所谓"，
但按规矩仍要先写后跑。

### 3.1 场景、种子、评测集
- TUM fr1/desk、fr3/long_office_household；种子 **k4、k5、k6**（k6 第一次使用，用来确认）。
- 所有判定用验证集（36 / 31 帧）；全部判定写定之后，测试集（36 / 32 帧）对所有 run 只评一次。
- **只用这一台电脑**（用户 2026-12-22 决定），GPU 训练串行（两个并行反而慢约 15 %）；CPU 工作与训练并行。

### 3.2 条件（每个场景、每个种子 33 个）
| 组 | 条件 |
|---|---|
| 参照 | Clean |
| 单独抖动 | 旋转、平移、混合（**同档**旋转 + 平移；不用旧的 2° + 3 cm），各 L3、L4、L5 |
| 单独漂移 | 航向漂移、平移漂移（`drift_trans`），各 L3、L4、L5 |
| 光度 | 曝光 L3、L4、L5；模糊 L6 |
| 位姿 × 位姿（会互相放大，每档都做） | 混合抖动 + 航向漂移，混合抖动 + 平移漂移，同档，L3、L4、L5 |
| 位姿 × 光度（"不放大"测试，只在最强档） | 混合抖动 L5 + 曝光 L5，混合抖动 L5 + 模糊 L6，航向漂移 L5 + 曝光 L5，航向漂移 L5 + 模糊 L6 |
| 错开的混合抖动（PSNR） | 旋转 L5 + 平移 L3，旋转 L3 + 平移 L5；另外在轨迹层面（只用 CPU）做完整的 3 × 3 |
| 展示 | 全部同时出现：混合抖动 L4 + 平移漂移 L4 + 曝光 L4 + 模糊 L4 |

- `drift_trans` 的 L3、L5 按第 18.1 节定标（目标 d̄ = WP2 两种漂移在该档 d̄ 的平均，定标种子 k = 100–115）。
- 错开的混合抖动要测的理由：旋转抖动会漏进平移的抖动判断（相邻帧基线约 3 cm，7° 旋转让平移残差多 3–4 mm，
  和 L3 平移抖动同量级），"旋转 L5 + 平移 L3"可能把准确的平移误判为有抖动。
- 漂移 × 光度也要测的理由：修漂移靠回环，回环的两帧在时间上隔得远，模糊和亮度差可能大得多，不能从"抖动 × 光度无关"推出来。

### 3.3 配置（全部带每帧曝光增益，评测用 P，同时记录 N；用户 2026-12-22 同意）
| 配置 | 跑哪些条件 | 说明 |
|---|---|---|
| **Frozen**（输入位姿，固定） | 全部 | 基线 |
| **Method B**（最终方法；2026-12-23 起是解算模式、配置 `e1h`，之前是 `e1s`，见规则 23.25） | 全部；输出与 Frozen 逐位相同的格子沿用 Frozen 的 run | 主方法 |
| **"两者都修"**（B3s 后再做 C1g；2026-12-23 起是 `e1hqs`，之前是 `e1qs`，没有训练过） | 所有含抖动的条件（组合、纯抖动、错开、交互、展示）；只训练输出与 B 不同的格子 | 分析组：组合上看收益，纯抖动上看误触发的代价 |
| **B3**（统一先验） | 只抖旋转的 L3–L5 | 第 21 节要求逐档报告 B3s − B3 |
| **Method A（H）** | Clean、三种 L5 抖动 | RGB 的标准做法（nerfstudio 相机优化，位姿学习率 1e-3） |
| **A+D**、**Frozen+D**（配置 `nf_depth`、`frozen_depth`，已加） | 同上 | 深度 L1 损失，权重 0.2、前 1000 步预热（第一轮代码的默认值，事后加入，不调）；Frozen+D 用来分开"深度损失改善地图"和"修位姿" |
| **Robust**（第三轮） | Clean、三种 L5 抖动 | Method B 的消融 |
| **外部 RGB-D 流程**：ORB-SLAM3 RGB-D（编译不顺或跟丢严重则退回 Open3D 重建流程） | Clean、三种 L5 抖动、两种 L4 漂移 | 用别人的方法做直接对照。喂**除评测帧以外的全部原始帧（30 Hz）**，因为训练帧在 fr3 只有约 2 Hz；评测帧图像一律不用。取训练帧上的位姿，用一次 SE(3) 刚体拟合放进输入位姿的坐标系，再像其他配置一样建图。报告里写明它用的帧比我们多 |
| **不带增益的对照**（plain，评测用 N） | Frozen、B、Robust 在 Clean、三种 L5 抖动、曝光 L5；Frozen 在两个"…+ 曝光 L5"交互条件 | 报告 Control 一节；k4、k5 已有的 plain run 若条件相同则沿用 |

Method A 的变体（S、L、D、+E）不重跑，用第二轮的结果并注明设置不同。

### 3.4 指标和判定
- 指标：PSNR（判定用）、SSIM、LPIPS、深度 MAE；不对齐的相机中心 RMSE 和旋转 RMS。
- **按文献协议重新打分**（只报告，不判定；用户决定保留）：所有 run 算 SE(3) 对齐后的 ATE；在 Clean、三种 L5 抖动、
  两种 L4 漂移上，对 Frozen、B 和 Clean 做测试时位姿优化后的 PSNR（地图冻结，逐个评测视角优化位姿）。
- **计算时间**：每个阶段的墙钟时间（匹配和 RANSAC、回环、解算、训练、P、外部流程、测试时位姿优化），报告中位数，写明 CPU 和 GPU 型号。
- 判定用语沿用第 11.3 节：**成立** = 两个场景各 3 个种子的配对差全部同号，且每个场景中位数 ≥ 0.3 dB；
  **保持** = 每个场景 PSNR 中位数下降 ≤ 0.2 dB。k6 在两个场景都与 k4、k5 方向相同，才写不加限定的结论。
- 比较：B 对 Frozen（每个条件、每档）；B 对 A、A+D、Robust、外部流程（它们跑的格子上）；A+D 对 A、A+D 对 Frozen+D、
  Frozen+D 对 Frozen；曝光：带增益加 P 对 plain（曝光 L3–L5 成立、Clean 保持）。分析组、B3、错开、展示只报告。
- **"不放大"测试**（位姿 × 光度，L5），三条都满足才算不放大：
  1. 位姿修正的增益（B − Frozen，dB）在组合上和只有位姿退化时相差 ≤ 0.3 dB（每个场景中位数）；
  2. 曝光修正的增益（增益加 P 对 plain）在组合上和只有曝光时相差 ≤ 0.3 dB；
  3. B 修完的轨迹误差变化 ≤ 0.1 cm / 0.1°。
  不满足的那种组合补跑 L3、L4（Frozen 和 B）；满足的话，报告据此说明不需要每档都组合。

### 3.5 规模和顺序
- 约 **620 次训练**，每次 7.5–8.5 分钟，在这台电脑上约 80–85 小时；开跑前约 1 天工程。
- 顺序：① 所有条件的 Frozen 和 B（k4 → k5 → k6）；② A、A+D、Frozen+D、Robust、外部流程；
  ③ 分析组、B3、错开、交互和不带增益的对照；④ 展示。**全部训练完之前不打分**，测试集最后只评一次。

### 3.6 开跑前的工程（按顺序）
1. 写规则第 23 节（上面 3.1–3.5），提交、推送。
2. **生成器**（bundle 的 `wp2gen/` 副本，同步到 `~/wp2_local/scripts_v4p`）：同档混合抖动；最多四种成分的组合（按
   `STACK_ORDER`）；`drift_trans` L3、L5 定标；所有条件的 k6，以及 k4、k5 缺的新条件；检查（`s03_70_check_condition.py`）
   全部 PASS；重新生成一个已有条件，必须逐位相同（同第 18.1 节）。
3. **解算模式 `e1s`（最终方法）和 `e1qs`（分析组）已实现**（2026-12-22：overlay 的 `robust3dgs/v4p/solve_v4p.py`、
   `robust3dgs/v3/psolve.py`、`robust3dgs/v3/package.py`；代码包 **`wp4v4p_bundle_20261222j`**；单元测试 23/23 通过，
   运行 `python tests/test_v4p_units.py`，不要用 `-m`）。**用之前先核对**：
   `bash code/check_e1s_k45.sh wp4v4p_bundle_20261222j`（k4、k5 的 36 格 × 2 个模式，8 个并行，约 30–40 分钟，
   之后本地重算 12 个抖动格子的 C1g，再 5–15 分钟）。逐位核对：无抖动时 `e1s` = `e1qs` = `e1t`；有抖动时
   `e1s` = `b3s`，`e1qs` = C1g(`b3s` 的输出)，不是只抖旋转的格子上还要 `e1qs` = `e1q`。上次启动后按用户决定停掉了，
   留下 3 个已完成且通过的 `e1s` 解算（脚本会跳过），没完成的已删除。
4. **方法配置**（`configs/wp4v3/methods.yaml`）：已加 `e1s`、`e1qs`（带增益）和 `e1s_plain`、`e1qs_plain`，以及
   `nf_depth`（A+D）、`frozen_depth`（Frozen+D）；这几项在 overlay 里，**不在代码包 j 里**，下一个代码包会带上。
   `frozen`、`nf`、`robust` 的带增益版本本来就有。还要做：B3 和 Robust 的带增益版本核对；A+D、Frozen+D 训练时要读深度图，
   先做一次冒烟训练，确认训练沙箱放开了深度图；**P 并进正式打分**，必须在 k4、k5 的 Frozen run 上逐位复现
   `outputs/expo_probe/` 里探针算出的 P。
5. **外部流程**：在 WSL 编译 ORB-SLAM3（Pangolin、OpenCV、Eigen）；按 TUM 的 associate 规则喂全部非评测帧
   （深度系数 5000，内参与我们的流程一致）；刚体放置；失败就退回 Open3D（pip）。轨迹只用 CPU。
6. **文献协议**：对齐 ATE（Umeyama SE(3)）；测试时位姿优化（每个评测视角固定步数，地图冻结）。
7. **计时**：补齐各阶段的墙钟时间。
8. **驱动**：队列脚本仿照 `code/formal_*_k45.sh`（解算、检查、打包、串行训练、记录）；长任务在 WSL 里用
   `setsid nohup` 脱离会话运行，GPU 队列运行时用 `code/keep_awake.ps1` 防睡眠；新会话收不到旧会话的后台通知，只能看日志文件。
9. **打分脚本**：仿照 `code/score_k45.py`，覆盖 3.4 的全部比较、"不放大"测试和 k6 方向检查，结果拷回仓库 `outputs/`。

## 4. 这次会话（2026-12-21 下午到 12-22 凌晨）做过的事
- 第 16–22 节：B3s 上 GPU；B3h；`drift_trans`（定义、定标、C0–C3 初筛、C1g）；两步版初筛（第 19 节不通过）；
  `e1q` 在 GPU 上测纯抖动的代价（20.1 不采用）；21 / 21.1 / 21.2（最终：所有抖动都用 B3s）；回环交叉验证（22.1 不通过）。
- 事后诊断：`drift_only_diag`（只修抖动 / 只修漂移 / 都修）。
- 调研报告（`reports/`，笔记在 `research_notes/`）：`位姿修正效果与文献对比`（客观水平：轨迹在完整 RGB-D SLAM 的区间；
  同样严格的协议下，几何修正比光度联合优化高一个量级；协议本身让修回比例差一个数量级）、`抖动与漂移的区分和联合修正`
  （文献都把两者放进同一个模型联合估计；只靠 RGB-D 分不开 1–2 cm 的漂移；需要 IMU、轮式里程计等独立参照）。
- 报告草稿：方法（4.2）和实验设置（4.3）写好了，见 §6。

## 5. 环境
- WSL Ubuntu，用户 `devcontainers`；conda 环境 `r3dgs-sfw`；GPU RTX 5070 Ti Laptop 12 GB；训练每次 7.5–8.5 分钟。
- 代码：`code/overlay`（对第三轮 bundle d 的改动）由 `code/build_bundle.sh <名字>` 组装到 `~/wp4v4p/code/<名字>`；
  最新的是 **`wp4v4p_bundle_20261222j`**（在 i 的基础上加了 `e1s`、`e1qs`；i 含 `e1q`、`drift_trans`、B3s、B3h、`e1t`）。
  `methods.yaml` 里后加的 `nf_depth`、`frozen_depth` 等不在 j 里，生成器改完后打下一个代码包。
- 数据和输出：`~/wp4v4p/`（`data/pkg`、`outputs/`、只读缓存）；WP2 条件在 `~/wp2_local/data/<scene>/`；
  带 `drift_trans` 的生成器在 `~/wp2_local/scripts_v4p`（旧副本 `scripts_v4p_bundle_e`）。
- WSL 从 PowerShell 调：把命令写进脚本文件，再 `wsl.exe -e bash <脚本>`（复杂引号会被改写）。
- 现成的驱动：`code/formal_b3s_k45.sh`、`formal_dtrans_k45.sh`、`formal_e1q_k45.sh`（解算、检查、打包、训练）；
  `code/score_k45.sh <bundle> score table`（打分，结果在 `~/wp4v4p/outputs/formal/interim_k45.md`，拷到仓库
  `outputs/formal_interim/`）；CPU 初筛脚本在 `scripts/`。
- 电源：插电 60 分钟空闲会睡眠，跑 GPU 时用 `code/keep_awake.ps1`。

## 6. 报告草稿（`report_wp4/`；正文只在本地，图、脚本和数据进 git）
- **主文件是 `overleaf/` 下的两个 .tex**（12-24 上午起，流程见第 0 节最上面一条）；`wp4.html` 是由它们生成的阅读版（目录、引用、TODO 计数、注释开关；公式用 MathJax，需要联网），不要手改。
  组员也在 Overleaf 上改，所以每次先向用户要当前的 .tex，放进 `overleaf_base/`，再在它上面改。改组员的句子用 `\mbcut`（红字删除线）和 `\mbnew`（黄底），整段替换的（Method B）不加批注，蓝字只标等结果的。
- 写法（也在自动记忆里）：**按论文写，不按实验日志写**：直接介绍最终的机制，不提先试过什么、早先的版本是什么，替代方案只在消融里比较；红字 = 理由不明显、有篇幅就留；蓝字 = 按最终结果改；绿字 = 写给组员的括注、提交前删；
  第三人称；正文不用冒号和破折号，尽量不用连字符；只写我们相对标准做法的改动和原因；方法部分只写最终方法；结果用 dB。
- 已写：4.1（改成第三人称）、4.2 开头、4.2.1 Method A、4.2.2 Method B（公式 1–3）、4.2.3 曝光和模糊（公式 4–5）、
  4.3 实验设置（只写和 WP2 不同的地方）。字数等最后再压（用户 2026-12-22）。
- 待改（2026-12-24）：开头的动机、Robust 的三个旧消融（附录 F）、图像噪声和减帧（附录 G）还是 `[TODO]`；
  L3、L4、组合条件、消融的训练出齐后补蓝色和占位的部分；H+Depth、H+Depth+E 的 TTO 出来后补进附录 D。结构和写法见第 0 节最上面一条。

## 7. 坑
- 规则写完先拿已知格子检查能不能满足；方法内部不能读参考位姿；事后的东西标"事后"。
- `tests.test_v4p_units` 会被 site-packages 里的 `tests` 包遮住，用 `python tests/test_v4p_units.py`。
- 草稿目录里只读的文件要先 `chmod -R u+w` 再删。
- 不要在 bash 脚本运行时编辑它。
- 宿主侧打分要先激活 conda（nvcc、CUDA_HOME），并把 `TORCH_EXTENSIONS_DIR` 指到校验过的只读副本（`score_k45.sh` 已做）。
- 工作区文件是 CRLF；拷到 WSL 时转 LF（`build_bundle.sh` 已做）；`code/`、`*.sh` 用 `.gitattributes` 固定为 LF。
- 同一个格子重训一次会有约 0.26 dB 的波动（GPU 不确定性）。
- （2026-12-22）WSL 后台任务：`setsid nohup ... &` 之后要 `sleep` 几秒再退出启动脚本，否则进程还没脱离就被带走；
  WSL 实例本身要有一个常驻的 `wsl.exe`（`Start-Process wsl.exe -e sleep infinity`）。
- （2026-12-22）CPU 超额订阅（负载 > 40）时 P 探针从约 10 s 变成 7 分钟（torch CPU 线程互相抢）；打分最好在 CPU 解算不多时做。
  解算的线程数不要改（BLAS 线程数可能影响逐位复现）。
- （2026-12-22）strace 会把多线程里的一次调用拆成 `<unfinished ...>` 和 `<... resumed>` 两行；bundle l 的访问检查已把续行的返回值写回前半行，
  所以编译器探测构建时路径（ENOENT）不再误报。
- （2026-12-22）组合条件里位姿分量先加漂移、再叠加抖动（`GEOM_APPLY_ORDER`），否则漂移按抖动后的路程累积，强几倍（规则 23.3）。

## 8. 关键文件
- `FROZEN_RULES_v4_pose.md`：规则和结果（1–22.1 节；下一节是 23）。
- `EXPERIMENTS.md`：每一步的记录（只追加）。
- `README_METHODS.md`：给组员的方法实现说明。
- `outputs/formal_interim/`：k4、k5 的中期打分表；`outputs/drift_trans/`、`combo_screen/`、`cv_drift_screen/`、
  `e1q_k45/`、`drift_only_diag/`、`expo_probe/`、`b3_prior_screen/`：各次初筛和诊断。
- `reports/`、`research_notes/`（仓库根目录）：调研报告和笔记。
