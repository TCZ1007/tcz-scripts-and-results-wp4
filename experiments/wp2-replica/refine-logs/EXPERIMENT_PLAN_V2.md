# Plan revision V2 — WP2 Replica：小扰动区间加密（fine round on small strengths）

**性质**：固定 3DGS 基线（Nerfstudio 1.1.5 `splatfacto` 默认设置）上的**分析研究**，不是新方法。本文件是冻结计划
[EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md)（下文"冻结计划 §n"）的**修订 V2**（§17 修订规则；用户闸门 3，用户已原则同意，DECISIONS O16）。
只加一组档位更细的 `fixed` run；不发明 claim、不调参、不做消融、不重算任何阈值；每档 2 次重复（k = 0, 1），seed 规则不变。
**Date**：2026-12-07（s12，编排步骤；`/experiment-plan`，按分析研究 + 差异修订使用：没有新方法、没有 claim 表、没有 3 seed 比较）。
**审查**：fresh-context Claude 子 agent（Codex 到 2026-12-10 09:11 不可用，O14；O16 允许以此代替），原始回答与处理见
[plan_review_V2_claude.md](plan_review_V2_claude.md)；Codex 复审在 s15 的差异审计中补做（O16）。
**凡本文件未改写的规则，一律按冻结计划（含修订 V1）原样执行。**

---

## 1. 时间与依据（修订记录要素）

- **决定时间**：2026-12-07 ≈ 12:0x CET（用户，O16）；本文件 2026-12-07 s12 写定。**在看过全部粗网格 validation 和 test 结果之后**：
  val 冻结 2026-12-06 18:19:55、manifest 锁 18:21:04、**test 开封 2026-12-06 18:21:07 CET**；结果文档 va `docs/results.md`（§4、§5、§6、§7.3）。
- **依据**（`docs/results.md` §4、§6；镜像 `../remote-mirror/va/docs/results.md`）：Replica 上 `fixed` 组的 (a) onset 大多是
  "≤ 最小档"（`report_val_frozen/onset_collapse.csv` 的 `fixed` 行：room0 8/8、office0 6/8 是 `at_or_below_smallest`，office0 只有 exposure 两行是区间）；(b) PSNR −1 dB 交点落在粗网格 fr3 第 1–2 档之间
  （`pose_rot`、`pose_trans`）、第 2–3 档（`exposure`）、第 3–4 档（`blur`，名义 30 Hz）；粗网格比值 r ≈ 4.3（位姿类）/ 3.4（exposure）/
  1.88（blur）不足以定位起点；大档位已明显退化。
- **原值**（冻结计划 §0、§1、§4.2、§6 第 1 条、§7.2、§10、§14 X10）："没有加密轮"（D1），每个 κ 只有 fr3 的 6 档，onset 区间分辨率 =
  粗网格比值 r；164 个 run。
- **新值**：在两场景、`fixed` 组、4 种 κ 上加 **15 个新档位**（§3 表），每档 k = 0, 1 → **60 个扰动 run**，外加每场景 1 个
  干净对照重跑（**2 个**，§4.3），共 **62 个 run**；评分在"粗 + 细"合并网格上**另出新表**，粗网格的全部数字、判定、表不变（§5）。
- **理由**：用户 2026-12-07："调整一下精细度，开始跑新一轮的实验吧（比较大的退化很明显的就不用再跑了，就只在较小的 disturbance
  区间再做一些退化的测试）"。
- **不改**：REQUIREMENTS D2–D5、F1–F7；数据、划分、归一化、初始化、视角（冻结计划 §2）；训练与指标（§3）；扰动定义、随机流、
  blur 时间基准（§4.1、§4.3）；评估（§5）；评分公式、calibration、q_low（§6）；粗网格 164 run 和它们的结果。
- D1 的"不做加密轮"由本修订按用户决定（O16）部分取消，**只**限于本文件的档位和 run；不是 v2 §7.2 的加密规则（那套规则没有
  "最小档以下"的分支，不能解决"≤ 最小档"，O16 alternative c）。

## 2. 范围（O16 边界内）

| 项 | V2 |
|---|---|
| arm | 只 `fixed`（`so3` 的 onset 在 0.24–2.93 的粗档位上，不在小区间；`so3` 干净参照本身比 `fixed` 低 3–6 dB，小档位信息少；O16） |
| κ | 4 种：`pose_rot`、`pose_trans`、`blur`、`exposure` |
| 场景 | `room0`、`office0`，**两场景同一套档位**（每 κ 一套） |
| 重复 | k = 0, 1；噪声流与 seed 规则原样（冻结计划 §4.1、§3.2：`machine.seed` = `train-cameras-sampling-seed` = k） |
| 干净参照 / calibration | 复用，不新增、不重算（`calibration.json` sha256 `a4466390…2675`，`val_frozen.json` `fb9c27b1…56df`） |
| 主机 | va GPU 6/7（冻结计划 §8 原样） |

## 3. 档位规则（机械、可复算；在任何新 run 之前写定，之后不看新结果改动）

### 3.1 输入文件（va 工作区；本地镜像 `../remote-mirror/va/`）

| 输入 | 文件 | sha256 |
|---|---|---|
| 粗档位 L（6 档）与 fr3 比值 r | `data/room0/levels.json` `kinds.<κ>.levels`、`kinds.<κ>.source_r`（office0 的 `levels` 逐元素相同，规则检查） | `801010069a19…4d0f`（room0）、`348f887f7ef6…491d`（office0） |
| Replica 探测起点 ℓ0（只记录量，只用于检查 C3） | `data/<scene>/levels.json` `kinds.<κ>.record_only.replica_l0` | 同上 |
| val (b) 结果 | `outputs/<scene>/report_val_frozen/onset_collapse.csv` 中 `arm = fixed`、`score_type = aligned`（主分数）的 `psnr_b`（`case`、`l_tol`、`crossing`） | `83ca5537…0f8d`（room0）、`f818e083…0b42`（office0） |

`round3(x) = float(format(x, ".3g"))`（`v2_common.round3`，冻结计划 §4.1 的取整，与粗档位相同的 3 位有效数字）。

### 3.2 规则（伪代码）

```
for κ in (pose_rot, pose_trans, blur, exposure):
    L  = levels.json(room0).kinds[κ].levels          # 6 个粗档位，升序；断言 == levels.json(office0).kinds[κ].levels
    r  = levels.json(room0).kinds[κ].source_r        # fr3 的等比比值（只作记录的量，s03 写入）
    for σ in (room0, office0):                       # val、fixed、aligned 的 (b)（v2_score.psnr_threshold 的输出）
        b = psnr_b(σ, κ)
        if   b.case == "interpolated": u_σ = index(L, b.l_tol) + 1   # 交点所在粗区间 (L[u_σ-1], L[u_σ]] 的上端
        elif b.case == "first_exceeds": u_σ = 0      # 最小档已超 1 dB：只加下方档位
        elif b.case == "no_crossing":   u_σ = 0      # 不到 1 dB：没有交点区间，只加下方档位
        else: STOP                                   # insufficient / degenerate：停下报告，不猜
    u  = max(u_room0, u_office0)                      # 两场景中"较大的交点"所在区间的上端（档位轴上）
    below = [ round3(L[0] * r**-1), round3(L[0] * r**-0.5) ]       # 最小粗档以下 2 个半步（m = 2）
    mids  = [ round3(sqrt(L[j] * L[j+1])) for j in 0 .. u-1 ]      # L[0]..L[u] 之间每个粗区间的几何中点
    NEW[κ]    = sorted(below + mids)                 # 只列新档位；粗档位不重跑
    REUSED[κ] = L[0 .. u]                             # 作为新网格格点复用的粗档位（已有 run，不重跑）
    MERGED[κ] = sorted(NEW[κ] ∪ L)                   # 评分用的合并网格（L 的 6 档全部保留）
```

说明：u 用的是**请求档位轴**上的 `l_tol`（最后一个 PSNR 损失 ≤ 1 dB 的粗档位），不直接拿 `crossing` 与 L 比较——`crossing` 是在
实测强度 ℓ̂ 的平均值轴上插值得到的（`v2_score.psnr_threshold`，`:325`），与请求档位不在同一轴（审查 V2-2）。本次 8 个 (scene, κ)
都是 `interpolated`，`crossing` 都在 (l_tol, 下一档] 里，两种写法给出同一个 u；`crossing` 只作记录（§3.3 表）。

检查（任一不满足 → 停下报告，不改规则）：
- **C1** `below[0] < below[1] < L[0]`；每个中点严格在两端之间 `L[j] < m_j < L[j+1]`；`NEW[κ]` 与 `L` 不相交、无重复。
- **C2** 每档 ≤ 该 κ 的原生上限（冻结计划 §4.2：30°、100 cm、4 EV、blur 0.033333 s），> 0。
- **C3**（下限的依据，见 §3.4）`NEW[κ][0] ≤ min(ℓ0(room0, κ), ℓ0(office0, κ))`。
- **C4** k = 0 的新条件输入哈希与所有已有 run 互不相同（冻结计划 §7.1 去重，s13 selftest 时检查）。

### 3.3 计算出的数值表（s12 由 §3.1 的镜像文件算出；本地复算脚本只在 scratchpad，结果写在这里）

| κ（单位） | 粗档位 L | r（fr3） | val (b)：l_tol room0 / office0；交点 room0 / office0（记录） | 上端 L[u] | **新档位 NEW**（下方 2 + 中点） | 复用的粗档位 | ℓ0 room0 / office0（C3） |
|---|---|---|---|---|---|---|---|
| `pose_rot`（°） | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19.0 | 4.28709 | 0.0132 / 0.0132；0.016867 / 0.023773 | 0.0563（u = 1） | **0.00308, 0.00638**, 0.0273 | 0.0132, 0.0563 | 0.009291 / 0.037163 → 0.00308 ≤ 0.009291 ✓ |
| `pose_trans`（cm） | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | 4.28709 | 0.0372 / 0.0372；0.078542 / 0.106166 | 0.159（u = 1） | **0.00868, 0.018**, 0.0769 | 0.0372, 0.159 | 0.052556 / 0.088388 → 0.00868 ≤ 0.052556 ✓ |
| `blur`（s，名义 30 Hz） | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | 1.87670 | 0.00486 / 0.00486；0.006485 / 0.008084 | 0.00913（u = 3） | **0.000741, 0.00101**, 0.0019, 0.00355, 0.00666 | 0.00139, 0.00259, 0.00486, 0.00913 | 0.001953 / 0.004645 → 0.000741 ≤ 0.001953 ✓ |
| `exposure`（EV） | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4.0 | 3.36359 | 0.0312 / 0.0312；0.037043 / 0.035407 | 0.105（u = 2） | **0.00276, 0.00507**, 0.017, 0.0572 | 0.0093, 0.0312, 0.105 | 0.0078125 / 0.015625 → 0.00276 ≤ 0.0078125 ✓ |

- 合计 **15 个新档位**（3 + 3 + 5 + 4）。C1、C2、C3 全部满足（s12 计算；fresh-context 审查独立复算相同，`plan_review_V2_claude.md` (i)）。8 个 `psnr_b` 都是 `interpolated`。
- 合并网格在 [NEW[κ][0], L[u]] 上相邻比值（取整后）：位姿类 2.06–2.07（≈ √4.29），blur 1.36–1.38（≈ √1.88），exposure 1.83–1.84
  （≈ √3.36）；L[u] 以上仍是粗网格比值 r。粗档位都是新网格的格点（L[0..u] 在合并网格中原值出现，run 复用）。
- 用 unaligned 交点（位姿类的次要分数）也落在同一粗区间（room0 `pose_trans` 0.1001、office0 0.1120 都在 (0.0372, 0.159]），所以
  主/次分数不影响 u。
- 新档位的命名照冻结计划 §4.2：例如 `room0_pose_rot_0p00308deg_k0_fixed`、`office0_blur_0p000741s_k1_fixed`、
  `room0_exposure_0p00276ev_k0_fixed`。

### 3.4 下限为什么是"最小粗档以下 2 个半步"

1. O16 要求每 κ 至少 2 个低于 fr3 最小档的新档位；用半步 √r 向下延伸，新网格在整个加密区间里是同一个对数步长（与中点相同），
   两个半步 = 一个完整的粗网格比值 r：最低新档位 = L[0] / r，即"fr3 阶梯再往下一档"。
2. **C3**：对 4 种 κ，最低新档位都 ≤ 两场景中较小的 Replica 探测起点 ℓ0（s03 只记录的量，冻结计划 §4.4：每帧效应首次达到
   门槛 0.5/ḡ px（位姿类）或 0.5 DN RMS（图像类）的探测档位）。所以新网格的下端在探测认为"单帧效应低于门槛"的强度上，
   上端在 (b) 交点所在粗区间的上端，覆盖从"探测上看不到变化"到"PSNR 掉 1 dB"的整个区间。ℓ0 只用作这条检查，不生成档位
   （它是逐场景的，而 O16 要求两场景同一套档位）。
3. blur 的最低档 0.000741 s 仍是名义 30 Hz 时间基准上的秒数（假设，冻结计划 §4.3）；每个条件照常记录模糊位移 px。
4. 最小的图像类档位（exposure 0.00276 EV、0.00507 EV，blur 0.000741 s、0.00101 s）在 8 位取整后可能有很多像素与干净图相同：s13 的
   selftest 对每个新档位记录训练帧相对干净图的 RMS（DN）和与干净图逐位相同的帧数（只记录；ℓ̂ 对 exposure 来自增益，不来自像素）。
- 规则写定后**不看新结果改动**；新结果显示 onset 仍"≤ 新最小档"时，只如实报告（"≤ 0.00308°"），不再加档（再加 = 新修订）。

### 3.5 没选的方案
- **四分之一步**（r^¼，粗档位仍是格点）：同一规则下新档位 29 个 → 116 run > 96 的上限（O16），不选。
- **按场景自己的 ℓ0 生成档位**：两场景档位不同，违反 O16"两场景同一套"。
- **v2 §7.2 加密规则**：没有"最小档以下"的分支（B0 只加重复），不能解决"≤ 最小档"（O16 alternative c）。
- **`so3` 一起加密**：O16 alternative a（run 数约翻倍，小档位信息少）。

## 4. run 列表与预算

### 4.1 run 列表

| 组 | 内容 | room0 | office0 | 合计 |
|---|---|---|---|---|
| V2-ctl（干净对照，先跑） | `<scene>_clean_k0_fixed__ctl_v2`：与已有 `<scene>_clean_k0_fixed` 同条件目录 `<scene>_clean`、同 seed 0、同配置；新 role `ctl_v2`，不进任何结果表 | 1 | 1 | **2** |
| V2-fine | 15 个新档位 × k ∈ {0, 1}，`fixed`：`pose_rot` 3、`pose_trans` 3、`blur` 5、`exposure` 4 档 | 30 | 30 | **60** |
| **合计** | | 31 | 31 | **62** |

- 新条件目录：每场景 `pose_rot` 6、`pose_trans` 6、`exposure` 8（随机类按 k 分目录）、`blur` 5（确定性，两个 k 共用目录，冻结计划 §4.1）= 25，
  两场景 50 个。
- run_id 由 `v2_runs.make_run_id` 生成；s14 的 run 列表写 `outputs/queue/runlist_s14_ctl.json`（2）和 `runlist_s14.json`（60），不改
  `runlist_s05.json`。

### 4.2 预算（上限：≤ 96 run、≤ 12 h；O16）

- 公式（冻结计划 §10 的投影，两槽位理想化满载）：P_V2 = n_fixed × t_fixed / 2 / 3600，t_fixed = **778.3 s**（s04 计时，`docs/timing.json`
  sha256 `ad11faca…67fe`）。
- **62 run → P_V2 = 62 × 778.3 / 2 / 3600 = 6.70 h**（GPU·h = 13.40）。只算 60 个扰动 run：6.49 h。
- 参考（不是门）：s05 实际墙钟 / 理想化 = 21.91 h / 18.66 h = 1.17（s05 报告）→ 实际约 7.9 h；另加每个条件的 CPU 生成（在队列的
  make 阶段内）。
- 上限核对：62 ≤ 96 ✓。**12 h 的读法待编排者确认**：按两槽位理想化时间（与冻结计划 §10 P 的定义、brief 的"va GPU 6/7 两槽"一致）
  6.70 h ≤ 12 h；按单卡 GPU·h 读则 13.40 h > 12 h（只算 60 个扰动 run 也有 12.97 GPU·h）。两种读法下 96 run 的上限分别是 10.4 h /
  20.8 GPU·h，只有前一种与"≤ 96 run"相容，所以本文件按前一种计划；**不自己砍**，若编排者按 GPU·h 读，停下交用户（brief）。
- 磁盘（冻结计划 §8 开跑门）：62 × 0.849 GB × 1.5 + 30 GB = 109 GB，且 va ≥ 150 GB 空闲。

### 4.3 干净对照（环境漂移检查）

- 目的：确认 va、env、代码、数据在 s05 之后没有漂移（同条件、同 seed 0 的 `fixed` 干净 run 应给出与原参照相近的指标）。
- 容差（val，主分数 aligned，`eval/val_metrics.json` `summary`），对每场景：
  - |PSNR_ctl − PSNR(`<scene>_clean_k0_fixed`)| ≤ max(0.10 dB, 该场景 5 个 `fixed` 干净参照 val PSNR 的极差)；
  - |SSIM_ctl − SSIM(`<scene>_clean_k0_fixed`)| ≤ max(0.0005, 5 个参照 val SSIM 的极差)。
  - 依据：s04 的计时 run `room0_clean_k0_fixed__timing_va` 与参照 `room0_clean_k0_fixed` 同条件同 seed，差 0.0116 dB、0.00004 SSIM
    （镜像 `outputs/room0/runs/*/a1/eval/val_metrics.json`：38.6790 vs 38.6674 dB）——不是逐位确定；5 个参照的极差 room0 0.063 dB /
    0.00017，office0 0.199 dB / 0.00014（同上文件）。所以门 = room0 0.10 dB / 0.0005，office0 0.199 dB / 0.0005。
  - 另外记录（只记录，不作门）：对照 run 在锁定 calibration 下的 (a) q 与类别（`v2_score.run_verdict`，与 5 个参照比较）、LPIPS 差、
    输入哈希 = 原参照的输入哈希（应相等）。
- 顺序与动作：s14 先只跑 V2-ctl（两槽位各 1 个）→ 检查；**任一场景不过 → 不开始 V2-fine**，停下交编排者/用户；不改任何粗网格数字。

## 5. 评分（锁定的 calibration 原样）

- **不重算任何阈值**：`calibration.json`（全局阈值、q_min、w、m̄、c_poor、δ_poor 等）与 `val_frozen.json` 的 `q_low`（来自粗网格的
  最终 val 运行集，冻结计划 §6 第 2 条）原样使用；新 run 只被这些阈值**评分**，不进入 calibration 或 q_low。
- 每个新 run：(a) 视角保留 q → 类别（stable / degraded / poor）、(c) 深度、ΔPSNR/ΔSSIM，公式同冻结计划 §6.2、§6.7；票数表仍 n ≤ 2
  （§6 第 1 条）。
- **合并网格的新表**：对每 (scene, `fixed`, κ, 分数类型)，在 MERGED[κ]（粗 6 档 + 新档位）上按冻结计划 §6.3–§6.7 重算 onset、collapse、
  (b) ℓ_tol 与 1 dB 交点（同一插值规则）、(c) onset。实现 = 已审的 `s04_60_report.score_scene`（它把 `outputs/<scene>/runs/` 里所有
  main-role run 与粗档位合并），写到**新目录** `outputs/<scene>/report_val_v2/`、`report_test_v2/`。
- **粗网格不变**：`report_val/`、`report_val_frozen/`、`report_test/`、`calibration/`、`val_frozen.json`、`manifest.lock.json`、
  `test_opened.json`、`test_opened/`、`manifest/`、`rules.json` 一字节不改；结果文档里粗网格的所有表与数字不变，V2 表**并列**在旁边
  （新小节，s16）。检查：s14 开始前与 s15 结束后这些文件的 sha256 列表相同（`decisions.jsonl`、`excluded_attempts.json`、`failures*.csv` 只追加：旧条目原样保留）；
  `results_check.py`、`figure_asserts.py`、`docs_check.py` 对粗网格部分照常全过。
- **合并网格上的"相邻"**：collapse = "两个相邻、可复现 poor 的档位中的第一个"，相邻指**合并网格**上的相邻档位。所以 V2 表的
  onset/collapse 是在合并网格上**按同一规则重新定义**的结果，不是对粗网格结果的"细化"：例如 room0 `fixed` `pose_rot` 的粗网格
  collapse 0.0132 来自相邻对 (0.0132, 0.0563)；合并网格上两者之间多了 0.0273，若它不是 poor，这对就不再相邻。结果文档照此措辞（审查 V2-7）。
- **stop reason**：粗网格表保留冻结计划 §6 第 4 条的"no densify by design (D1)"；V2 表写"V2 fine round by a fixed rule (O16); no
  further levels"。
- **V2 运行集断言**：V2 报告包装脚本断言"被评分的 V2 run 集合 = `runlist_s14.json` 中有最终成功尝试的 run"（`v2_results.collect`
  `:133` 会静默跳过 `parse_run_id` 拒绝的 run id，白名单写错时 run 会悄悄丢失，审查 V2-4）。
- **s14 之后不再在工作区模式下重跑粗网格的 `s04_60_report.py` 默认 CLI 或 `s04_62_verify.py` 的 scores 复核**：一旦 V2 run 能被
  解析为 main run，它们会把 V2 run 当成"多出的 run"（val CLI 会用合并表覆盖 `report_val/`）。粗网格不变由 sha256 列表比较证明。
- **排除的尝试与失败记录**：s14 的自动重试（S05-5）和失败会追加到 `outputs/excluded_attempts.json`、`failures*.csv`（队列代码不改）。
  本地 `docs_check.py` C2（"两个排除的尝试 = s04 冒烟 a1"）等粗网格检查要在 s15 改为只看粗网格的 run id（runlist_s05 + s04），V2 的
  条目在 V2 小节另行检查（检查脚本改动进入 s15 Codex 审计范围）。
- `so3` 没有新 run，合并表里的 `so3` 行与粗网格相同，V2 表只列 `fixed`。
- 措辞：onset 区间分辨率写"粗网格 + V2 一轮加密（半步 √r）、2 次重复下"；仍"≤ 最小档"的写"≤ 新最小档 x"。

## 6. test：次要；V2 的封存 / 锁 / 开封

- test 在 2026-12-06 18:21:07 CET 已经打开（粗网格）；V2 的档位只用 val 交点算出，但决定时 test 结果已可见。**新 run 的 test 结果照常
  计算，标为次要，注明"test opened before this round's levels were chosen"**；val 为主。
- 新 run 的评测照常把 test 指标写进 `sealed/`（评测脚本不改）。V2 沿用"先冻结 val、再锁、再开 test"的顺序（是记录纪律，不再是盲测）：
  1. 全部 62 个 run 完成或按冻结计划 §8 记失败；对照检查通过；
  2. V2 val 表 `report_val_v2/` → `outputs/val_frozen_v2.json`（V2 run 集合与 sha256、`report_val_v2/*` 的 sha256、复用的
     `calibration.json`、`val_frozen.json` sha256）；
  3. 封存扫描（`s04_80_scan_sealed.py`，含新脚本）0 个发现 → `outputs/manifest_v2.lock.json`（V2 的 62 行：尝试、状态、val 指标 sha256、
     评测记录里的 sealed sha256、输入哈希、slim sha256；外加 `manifest.lock.json`、`val_frozen_v2.json`、calibration lock 的 sha256）；
  4. `outputs/test_opened_v2.json` → 把 V2 run 的 sealed test 指标复制到 `outputs/test_opened_v2/<run>__a<N>.json`，sha256 = manifest_v2；
  5. `report_test_v2/`（干净参照的 test 表用已有 `test_opened/` 副本）。
  - 时间顺序：`val_frozen_v2` < `manifest_v2.lock` < `test_opened_v2` < 任何 V2 test 结果文件（s15 检查）。
  - 实现：V2 的开封与提取写成 `open_test.py` 的新子命令（`open-v2`、`extract-v2`；`open_test.py` 已在封存扫描的 `ALLOW_ANY` 里），
    `extract-v2` 只在 `manifest_v2.lock.json` 与 `test_opened_v2.json` 都有效（`test_opened_v2` 记录的 manifest_v2 sha256 = 当前文件）时
    才读 `sealed/`（`test_is_open_v2` 守卫），否则拒绝；s13 加负对照（锁之前提取 → 拒绝）。
  - 简化（写明）：粗网格的 `test_opened.json` 已存在，`v2_runs.read_sealed_bytes` 本身不再阻止读取；V2 的顺序靠上面的守卫、脚本流程
    与封存扫描保证。粗网格的 `manifest.lock.json` / `test_opened.json` 不改、不重建。

## 7. 执行步骤与门（s13–s17；编排者逐步放行）

| 步骤 | 内容 | 通过条件（摘要） |
|---|---|---|
| s13 代码 + 数据（CPU） | §8 的最小改动 + 新脚本；每场景 `levels_v2.json` + 锁（值 = §3.3 表，逐元素 `==`，并由 §3.2 规则从输入文件重算相等）；新档位 selftest 条件（每 κ 每新档 k = 0，`selftest_v2_k0`）+ 条件检查（P01–P05、N1、PLY）、blur `n_time_clamped` = 0、C4 输入哈希互异；离线测试（旧的全过，含 t26 封存扫描 + 新增）；负对照（含锁前 `extract-v2` → 拒绝）；fresh-context Claude 代码审查（O16） | 全部满足；GPU 上无本实验进程；粗网格文件 sha256 不变 |
| s14 GPU | V2-ctl（2）→ 对照检查（§4.3）→ V2-fine（60），静态队列 va GPU 6/7 | 62 个完成或记失败；post 检查全 true；对照过门；无 test 读取；同步 |
| s15 结果 + 差异审计 | §5 新表、§6 锁与开封；Codex 审 V2 + 代码差异 + A11/A12 re2（O14、O16） | 时间顺序、粗网格不变、检查脚本全过；Codex 无未解决 MAJOR（影响条件或评分的发现 → 受影响 run 重跑，O16 已接受的风险） |
| s16 文档 | 结果文档 V2 小节（EN/ZH）+ O15 的 V1 措辞 | 数字检查覆盖 V2 小节 |
| s17 site | 重建 | build 0 错误 |

停止条件（冻结计划 §7、§8 原样）：检查失败、重试后仍失败 > 3、磁盘运行门、va 不可用；外加对照不过门（§4.3）。

## 8. 代码影响（s13 实施；本表是 s12 的预估，s13 用离线测试与 §9 追踪复核）

结论：**不能只加数据**。`v2_runs.planned_or_raise` 按设计（C5）只允许冻结常数表 `V.REPLICA_LEVELS` 里的档位和 3 个 role；所以至少
要改常数表与 run-spec 白名单、队列的 run 列表、test 副本的查找、封存扫描的允许表。评分、条件生成、扰动、评测代码不改。

| 文件:行（va 部署脚本，镜像 `../remote-mirror/va/scripts/`） | 假定 | 必须改？ | 最小改动 |
|---|---|---|---|
| `v2_common.py:84-93` `REPLICA_LEVELS`（"用于限定可执行 run spec，C5"） | 档位 = fr3 的 6 档 | **是** | 新增常数 `REPLICA_LEVELS_V2`（§3.3 的 15 档）；`REPLICA_LEVELS` 不动 |
| `v2_runs.py:43` `ROLES`、`:44` `ROLE_HOST` | 只有 main / smoke_va / timing_va；`ROLE_HOST` 被 `s04_20_collect.py:89` 用来核对主机 | **是** | `ROLES` 加 `"ctl_v2"`；`ROLE_HOST` 加 `"ctl_v2": "va"` |
| `v2_runs.py:166-191` `planned_or_raise` | 非 main 只许 room0 clean k0；档位必须在 `REPLICA_LEVELS` | **是** | `ctl_v2`：只许 clean、k0、`fixed`、两场景；单一 κ 档位在 `REPLICA_LEVELS_V2[κ]` 时只许 `fixed`、k ∈ {0,1}（`so3` 拒绝） |
| `v2_queue.py:30` `STEPS`、`:57-75` `runlist` | 步骤 = s04_smoke / s04_timing / s05（164） | **是** | 加 `s14_ctl`（2）与 `s14`（60）：从 `levels_v2.json`（验锁，且 == `REPLICA_LEVELS_V2`）生成，数量门 2 / 60；`campaign_runs`（164）不动 |
| `v2_results.py:107-117` `opened_test_tables` | test 副本只在 `test_opened/`，只对 `manifest.lock.json` 核对 | **是**（V2 test 表） | 对 `manifest_v2.lock.json` 里的 run 读 `test_opened_v2/` 副本并对 manifest_v2 核对；粗网格路径不变 |
| `v2_results.py:133-144` `collect` | 静默跳过 `parse_run_id` 拒绝的 run id | 否 | V2 包装脚本断言运行集（§5），白名单错误不能静默丢 run |
| `s04_60_report.py:117-119`（`coarse` ∪ 找到的 run 档位，`:119` `lvset`）、`:190` `write_report(subdir=)` | 无（已能合并） | 否 | 新包装脚本调用 `score_scene` + `write_report(subdir="report_<split>_v2")` + `s04_62_verify.scores_errors`。**注意**：s14 之后不得再用默认 CLI 写 `report_val/`（val 会被合并表覆盖；test 会因 V2 run 不在 manifest 而报错）。可选防护：CLI 在场景有 `runlist_s05` 以外的 main run 时拒绝写默认目录。包装脚本断言 V2 运行集（§5） |
| `v2_score.py:257` `onset_collapse`、`:325` `psnr_threshold` | 无（任意档数） | 否 | —（`:432`、`joint_axis` 的 `len == 6` / `range(6)` 只在加密/联合函数里，不调用） |
| `v2_cond.py:307-315` | 生产条件需要 `levels.lock.json` 有效 | 否 | 不检查档位是否在 `levels.json` 里；噪声流 `v2_common.stream`（`:234`，spawn_key = (scene_id, kind_id, k[, j])，不含档位）：`draw_pose_z`（`:240`）、`draw_exposure_z`（`:246`，`v2_cond.py:180` 用 g = 档位 × z）→ 新旧档位每个 k 共用同一 z（CRN） |
| `s03_50_levels.py`（`equal_to_source_elementwise`、`equal_to_V_REPLICA_LEVELS`） | 6 档 = fr3 | 否（不重跑） | 新脚本写 `levels_v2.json` + 锁；`levels.json` 不动 |
| `s03_60_make_condition.py` | 无 | 否 | 可直接建 selftest 组的新档位条件 |
| `s03_91_selftest_checks.py:42-51` | 读 `levels.json` 的 6 档；组名写死 `selftest_levels_k0`（`:47`）；会删掉并重建 `selftest_rebuild`；检查 4 个 κ 都在 | 是（或新写） | 推荐新写一个只读的 V2 selftest 检查（组 `selftest_v2_k0`、期望名单来自 `levels_v2.json`、不碰 `selftest_rebuild`）；若改成参数，组名、期望名单、κ 检查都要跟着参数走 |
| `s03_70_check_condition.py` | 无 | 否 | — |
| `s04_70_queue.py:113`、`:188` | `--step` 取自 `Q.STEPS`；只有 s05 被拒 | 否 | — |
| `s04_20_collect.py:135-138` | 粗档位位姿 run 只在 va | 否 | 只在 host ≠ va 时生效 |
| `s04_10_run.sh`、`v2_runpy.py`、`s04_30_evaluate.py` | role 通用（预期） | 否（s13 核实 `ctl_v2` 能通过） | — |
| `lock_manifest.py` | `PLANNED_STEPS = ("s05",)` | 否（不再运行） | 新脚本做 V2 的 val 冻结 + `manifest_v2.lock.json`（§6） |
| `open_test.py` | 只开一次（`test_opened.json`）；只核对 `manifest.lock.json` | **是** | 新子命令 `open-v2`（写 `test_opened_v2.json`，要求 `manifest_v2.lock.json` 存在且时间更早）与 `extract-v2`（`test_is_open_v2` 守卫，副本写 `test_opened_v2/`，对 manifest_v2 核对 sha256）；原子命令不变。放在这里是因为 `open_test.py` 已在封存扫描的 `ALLOW_ANY` |
| `v2_campaign.py`、`s04_71_campaign.py` | 164 run 战役 | 否（不用；静态队列） | — |
| `v2_results.py:36-40` `rules.json` | 无加密 | 否 | V2 规则写新文件 `rules_v2.json` |
| `s04_05_guard.sh:26-38` | 记录 `levels.json` 等 | 否 | 数据树 digest 会因 `levels_v2.json*` 变化（预期，记录）；`conditions_tree` 每场景 +25 目录 |
| `s04_80_scan_sealed.py:36` `ALLOW_ANY`、`:43` `TRAVERSAL_OK`、`:135-148` | 只有 `v2_runs.py`、`open_test.py`、扫描器自己可以调 `read_sealed_bytes`；其他文件里的 `os.listdir`/`glob` 必须在 `TRAVERSAL_OK` | **是**（审查 V2-1，MAJOR） | 新脚本里的目录遍历加 `TRAVERSAL_OK` 条目（带理由），或改用 `v2_runs.walk_unsealed`；V2 提取放在 `open_test.py`（见上）则 `ALLOW_ANY` 不改。`tests/test_offline_b.py:857-869`（t26）对真实 scripts 目录跑扫描，s13 必须保持它通过；V2 锁前重跑扫描 = 0 个发现 |
| `tests/test_offline_b.py:454-468`（`ROLES` 循环、坏 run id 列表）、`tests/campaign_sim.py` | 3 个 role、164 run | 否（预期仍过） | 新增测试：V2 档位表 = 本计划；`parse_run_id` 接受/拒绝矩阵（新档位 `so3`、k2、表外档位、`ctl_v2` 的 so3/k1/扰动都拒绝）；`runlist("s14")` = 60 的独立期望列表、`s14_ctl` = 2；V2 test 副本不符 manifest_v2 → 拒绝；V2 报告不写入粗网格目录 |
| 本地检查脚本 `scripts/{results_check,figure_asserts,docs_check,s06_results_lib,s07_figlib}.py` | 读 `report_val_frozen` / `report_test` / `manifest.lock.json`；`docs_check.py:214` C2 断言 `excluded_attempts.json` 恰好是两个 s04 冒烟 a1 | C2 视 s14 而定（s15） | s14 若有排除的尝试，C2 改为只看粗网格 run id（runlist_s05 + s04）；V2 小节的检查在 s15/s16 新增（进入 Codex 差异审计） |
| `s04_62_verify.py`（工作区模式的 scores 复核） | run 集合 = 粗网格 | 否 | s14 之后不在工作区模式下复核粗网格 scores（会把 V2 run 当成多出的 run，§5） |

新写（s13）：`levels_v2.json` 写入 + 锁（含 §3.2 重算门）、V2 selftest 检查（含最小档位的 RMS DN 与相同帧数记录，§3.4）、V2 报告包装
（运行集断言）、V2 val 冻结 + `manifest_v2.lock.json`、对照检查；`open_test.py` 的 `open-v2` / `extract-v2` 子命令。
所有改动与新文件 → fresh-context Claude 审查（s13），Codex 在 s15 复审（O16）。部署记录与 guard 照 s04/s05 的做法更新。

## 9. 风险

- **Codex 稍后发现影响条件或评分的问题** → 受影响 run 重跑（O16 接受；代码改动最小化、离线测试 + 负对照在上 GPU 之前）。
- **最小新档位仍判 degraded**（(a) 对位姿类过敏，v2 O15）→ 如实写"≤ 新最小档"，不再加档。
- **极小档位的条件与干净输入几乎相同**（例如 exposure 0.00276 EV 的 8 位取整）→ C4 输入哈希检查；若与已有 run 相同按 §7.1 去重并记录。
- **对照漂移** → 停在 s14 开头（§4.3）。
- **误覆盖粗网格表** → 新目录 + s14 前/s15 后的 sha256 列表比较。

## 10. 与冻结计划的差异（V2）

| # | 冻结计划 | V2 | 理由 |
|---|---|---|---|
| Y1 | 没有加密轮（D1，§6 第 1 条、§7.2、X10） | 一轮固定规则的小区间加密，只 `fixed`，15 档 × 2 k × 2 场景 | O16（用户） |
| Y2 | 档位 = fr3 的 6 档（§4.2） | 粗 6 档不变 + `levels_v2.json` 的 15 档（§3） | O16；规则机械，粗档位为格点 |
| Y3 | 164 run（§10） | + 62（60 fine + 2 对照），≈ 6.70 h 理想化 | O16 上限 ≤ 96 / ≤ 12 h |
| Y4 | onset 等只在粗网格上（§6） | 合并网格新表，粗表不变（§5） | O16 |
| Y5 | test 封存 → 一次开封（§6.8） | V2：val 冻结 → manifest_v2 锁 → test_opened_v2；test 次要（§6） | test 已开（O16） |
| Y6 | run role 3 种（§9、X17） | + `ctl_v2`（干净对照，不进结果表） | 环境漂移检查（brief） |
| Y7 | 一个 run 列表 `runlist_s05.json`（X23），`lock_manifest.PLANNED_STEPS = ("s05",)` | 另加 `runlist_s14_ctl.json`（2）、`runlist_s14.json`（60）；`runlist_s05.json` 与 `PLANNED_STEPS` 不变；V2 的锁是 `manifest_v2.lock.json` | X23 的扩展；粗网格的锁不重建 |
| Y8 | 可执行 run 白名单 = 冻结常数 `REPLICA_LEVELS`（§9，s03 C5） | 白名单加 `REPLICA_LEVELS_V2`（只 `fixed`、k 0/1）和 `ctl_v2`（只 clean k0 `fixed`） | V2 run 必须可执行；其余仍拒绝 |
| Y9 | stop reason "no densify by design (D1)"（§6 第 4 条） | 粗网格表不变；V2 表写"V2 fine round by a fixed rule (O16); no further levels" | O16 |
| Y10 | collapse 的"相邻"= 粗网格相邻 | V2 表里 = 合并网格相邻（§5），粗表不变 | 同一规则在新网格上重算 |

## 11. 检查清单
- [x] 时间：在看过粗网格 val 与 test 之后决定（§1）
- [x] 机械规则 + 伪代码 + 数值表，输入文件带 sha256，可复算（§3）
- [x] 只 `fixed`、4 κ、两场景同一套、下方 ≥ 2 档、中点到较大 (b) 交点所在粗区间上端、粗档位复用（§2、§3）
- [x] run 列表 62 ≤ 96；对照与容差（§4.3）
- [ ] 12 h 上限的读法（两槽位理想化 6.70 h ✓ / 单卡 GPU·h 13.40 h ✗）→ 编排者确认（§4.2）
- [x] 评分用锁定 calibration 与 q_low，不重算；粗网格数字与表不变（§5）
- [x] test 次要并注明（§6）；V2 封存/锁/开封流程（§6）
- [x] 代码影响清单（§8）
- [x] 没有 claim、调参、消融；2 次重复不变
