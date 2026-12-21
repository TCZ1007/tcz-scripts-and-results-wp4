# 实验记录：wp4-v4-pilot（只追加，不删改旧行）

2026-12-20：本文件之前的结果都是 CPU 上的轨迹实验，没有训练过地图。指标是训练相机中心的不对齐 RMSE（cm，相对动捕参考）。本地训练的环境（`r3dgs-sfw`）和第三轮不同，所以之后本地训练的数字不能和第三轮的数字直接比较。

| Run | Date | Commit | Change vs previous | Command / config | Result | Checkpoint | Verdict |
|---|---|---|---|---|---|---|---|
| diag-s00 | 2026-12-20 | 781c14fa + 未提交 | 第一次在真实数据上诊断边估计方式 | `scripts/s00_diag.py --root data/tool --scene {fr1,fr3} --k {3,4,5}` | 复现了存档的边；`reproj_all` 让 Clean 轨迹 2.41→1.90（fr1）、1.81→1.39–1.50（fr3）；落点误差中位数 6.2→5.3 px（fr1）、3.7→3.3 px（fr3） | `outputs/diag_*.md`、`Y_*.npz` | 采用重投影精修 |
| diag-s01/s02 | 2026-12-20 | 同上 | 检验固定偏移和时间偏移 | `scripts/s01_offset_fit.py`、`s02_time_shift.py` | NF 的平移误差有 60–80 % 是相机坐标系里沿光轴后退 1.4–2.0 cm；各方法位姿比参考早 13–17 ms，但平移时间只改善约 0.3 px | `outputs/offset_fit.json`、`time_shift.json` | 时间偏移不值得补偿；NF 偏移原因未明 |
| loops-s03 | 2026-12-20 | 同上 | 用本地 RGB 生成真实回环边，按 L1–L4 验证 | `scripts/s03_loops.py all` | 闸门 1 全部通过；fr1 约 2,740 条、1.63 cm / 0.99°；fr3 约 980 条、1.56 cm / 0.57°；粗差 ≤ 0.2 % | `outputs/loops/` | 回环边可用 |
| backends-s04 | 2026-12-20 | 同上 | 8 种后端设置 × 8 类输入 × 2 场景 × 3 种子 | `scripts/s04_backends.py` | 按冻结规则第 5 节没有可接受的设置（规则有缺陷）；修订后 B3 唯一可接受；抖动判断 48/48 全对 | `outputs/backends/summary.md`、`cells_*.json` | B3 进入试点；规则改为修订 1 |
| scale-s05 | 2026-12-20 | 同上 | 诊断图像几何与动捕的尺度差（读参考位姿） | `scripts/s05_scale_check.py` | 边与参考位移的长度比：fr1 0.983–0.986，fr3 0.996–1.004 | `outputs/backends/scale_check.json` | 解释了 κ 自由的 drift 拟合为何在 fr1 失败 |
| explore-s06 | 2026-12-20 | 同上 | 事后探索：κ 固定为 0 | `scripts/s06_explore_rotonly.py` | Yaw L4：fr1 1.39→0.18、fr3 4.82→0.66；Clean：fr1 0→0.17、fr3 0→0.69；两组变量在 fr3 Mixed+Yaw L4 上 5.60→1.74 | `outputs/backends/explore_rotonly.md` | E1 作为候选进入试点（事后选择，需要验证） |

2026-12-20 22:01 起是 GPU 试点阶段，判定规则见 `FROZEN_RULES_v4_pose.md` 第 9 节（冻结于 e6ebb227）。代码是第三轮 bundle d 加 `code/overlay`，由 `code/build_bundle.sh` 在 WSL 里组装（`~/wp4v4p/code/<bundle>`）；数据和输出在 WSL 的 `~/wp4v4p/`。下面先是不产生画质数据的准备步骤。

| Run | Date | Commit | Change vs previous | Command / config | Result | Checkpoint | Verdict |
|---|---|---|---|---|---|---|---|
| port-check | 2026-12-20 | 2e5c9359 | B3 / E1 移进沙箱可用的模块 `robust3dgs.v4p`，对照 CPU 脚本的存档结果 | `code/checks/check_v4p_port.py --scene {fr1,fr3} --k 3` | 两个场景全部通过：间隔边、回环边的集合完全相同（fr1 561 / 2737，fr3 422 / 979）；抖动比值差 ≤ 1.2·10⁻⁶，B1 中心误差差 ≤ 10⁻⁶ cm，ω 差 ≤ 1.2·10⁻⁷ °。精修后的边差约 2·10⁻⁸（scipy 的 xtol，跨环境），容差因此设为 10⁻⁶ | — | 移植无误 |
| conditions | 2026-12-20 | 78e7fd34 | 生成试点缺的 WP2 条件（第三轮 wp2gen 副本，组 `v4p`），并检查所有要用的条件 | `code/make_conditions.sh` | 新生成 8 个：两场景的 Clean、Exposure L5 k3、Mixed k3，fr3 的 Yaw L4、Blur；沿用 fr1 的 Yaw L4、Blur。10 个条件的 WP2 检查（FILES、ID、P01–P05、PLY、N1）全部通过。WP2 原有的 `conditions/<scene>_clean` 是从主机 forge 拷来的，文件哈希与 WP2 清单一致，但只读属性丢了，点云在本机重建后不逐字节相同，所以改用本地重新生成的 Clean | `~/wp2_local/data/<scene>/v4p/`、`~/wp4v4p/outputs/cond_checks/` | 数据可用 |
| packages | 2026-12-20 | 78e7fd34 | 第三轮打包器加图像类条件（曝光、模糊有自己的帧池） | `run_pilot.sh <bundle> packages` | 10 个 N 包全部通过包扫描 | `~/wp4v4p/data/pkg/` | — |
| probes | 2026-12-20 | 78e7fd34 | 沙箱反向对照和 GPU 探针（bundle d） | `run_pilot.sh wp4v4p_bundle_20261220d probes` | 8 个反向对照全部正确（P-solve、P-map 各 4 个禁读文件：打不开，检查器判 FAIL）；GPU 探针：gsplat 从只读缓存加载，数据解析器相机与包差 3.9·10⁻⁸，渲染正常，访问检查 0 违规、7 条豁免（open3d 的库搜索路径 6 条、conda gcc 的编译期路径 1 条，均为本机不存在路径的 ENOENT 探测）。bundle b、c 的失败尝试在 `~/wp4v4p/attempts/` | `~/wp4v4p/probes/` | 沙箱可用 |
| caches | 2026-12-20 | 9af851e2 | 间隔匹配缓存和全帧对回环匹配缓存（P-solve 沙箱，bundle e） | `run_pilot.sh wp4v4p_bundle_20261220e caches` | 每个场景 3 个帧池（干净、曝光、模糊）各一份，访问检查全部通过；回环匹配每个帧池 28–58 s。bundle d 时 fr1 模糊的缓存因 strace 在进程退出时打印的一行 `???( <unfinished ...>` 被判失败，bundle e 起只在该线程下一行就是退出时接受 | `~/wp4v4p/outputs/{match_cache_v3,loop_cache_v4p}/` | — |
| solves | 2026-12-20 | 9af851e2 | B3 / E1 / Robust 解算（P-solve 沙箱，种子 k3） | `run_pilot.sh wp4v4p_bundle_20261220e solves` | 20 个解算全部退出 0、访问检查通过；B3 每个约 35 s，E1 82–260 s | `~/wp4v4p/outputs/<scene>/traj/` | — |
| cpu-check-9.7 | 2026-12-20 | 9af851e2 | 第 9.7 节 GPU 前检查（只看方法自己的输出） | `run_pilot.sh … cpucheck` | 抖动判断在 Exposure L5 和 Blur 上两个场景都判"无抖动"（比值 1.45–2.88），B3 原样返回输入。E1 接受的回环：fr1 曝光 1666、模糊 1381（Clean 2737），fr3 866、885（Clean 979）；E1 输出与它在 Clean 上的输出相差 0.04–0.11 cm，fr1 Blur 0.110 cm > 0.1 cm，按 9.7 记一笔，留给正式实验第 8 节 (a) | `~/wp4v4p/outputs/pilot/cpu_check.json` | 允许 GPU |
| repro | 2026-12-20 | 9af851e2 | 与第三轮 tool 数据对照（离线） | `code/checks/check_repro.py`、`check_repro_detail.py` | Clean 输入位姿逐位相同；Mixed k3 最大差 1.1·10⁻¹⁶；间隔匹配缓存键相同，匹配、候选、抽样、深度全同，只有像素坐标差 ≤ 0.0011 px、比值差 ≤ 0.0012（OpenCV 版本）；回环帧对与 CPU 试点完全相同（6763 / 3452）；Mixed 上 Robust 轨迹与第三轮差 5·10⁻⁸ m（fr1）、4·10⁻¹⁰ m（fr3） | `~/wp4v4p/outputs/pilot/repro_check.json` | 本地复现了第三轮 |
| P1 | 2026-12-21 | 89bcd92f | GPU 试点 P1：Clean、Exposure L5 × plain、Frozen，种子 k3，两场景共 8 次（bundle e，每次训练 402–467 s，打分约 12 s） | `code/gpu_queue.sh wp4v4p_bundle_20261220e …`（`run P1`、`decide P1`） | 验证集 PSNR（N，dB）：fr1 Clean plain 22.34 / Frozen 20.73，Exposure plain 20.48 / Frozen 20.59；fr3 Clean 23.25 / 21.66，Exposure 19.71 / 21.61。Exposure 上 Frozen − plain：+0.10 / +1.90（不下结论）；Clean：−1.61 / −1.59（不保持）。额外打分（不参与判定）：Clean 上 I 22.57 / 23.63、S 22.55 / 23.63（高于 plain）；Exposure 上 I 17.04 / 18.29，S 20.40 / 21.61，I−inj 22.43 / 23.40 | `~/wp4v4p/outputs/<scene>/runs/`、`outputs/pilot/decision_P1.{json,md}` | **不采用**：E* = plain；正式实验不设曝光修正，Frozen 作为负结果报告（9.4） |
| P2 | 2026-12-21 | 8f797bd6 | GPU 试点 P2：Mixed 上 Robust 对 B3，建图都用 E* = plain，种子 k3，两场景共 4 次 | `gpu_queue.sh`（`run P2`、`decide P2`） | 验证集 PSNR（N，dB）：fr1 Robust 18.17 / B3 18.75，fr3 19.80 / 20.33；B3 − Robust：+0.58 / +0.54（9.9 的线性外推约 +0.6） | `outputs/pilot/decision_P2.{json,md}` | **采用**：B3 取代 Robust（9.5） |
| P3a | 2026-12-21 | 8f797bd6 | GPU 试点 P3a：Clean 上 E1（建图 plain），对照 P1 的 plain Clean（= B3 Clean），种子 k3，两场景共 2 次 | `gpu_queue.sh`（`run P3a`、`decide P3a`） | 验证集 PSNR（N，dB）：fr1 B3 22.34 / E1 22.04，fr3 23.25 / 22.49；E1 − B3：−0.29 / −0.77（9.9 预计 −0.46 / −0.76） | `outputs/pilot/decision_P3a.{json,md}` | **E1 不采用**（fr3 不保持）；P3b 不跑（9.6），省 4 次 |

试点结论（按第 9 节冻结规则，2026-12-21 约 01:30 得出，共 14 次 GPU 训练，全部训练、访问检查、打分通过）：位姿修正用 B3（取代 Robust）；不修 drift（E1 不进正式实验）；不修曝光（Frozen 作为负结果报告）；建图方式 plain。

以下是正式实验的准备。正式计划（`FROZEN_RULES_v4_pose.md` 第 11 节）还是草稿、未冻结，所以这里只生成数据、只训练，**不打分**。

| Run | Date | Commit | Change vs previous | Command / config | Result | Checkpoint | Verdict |
|---|---|---|---|---|---|---|---|
| formal-conditions | 2026-12-21 | 83f59d52 | k4、k5 的 Rotation L5、Translation L5、Mixed、Exposure L5，以及两场景的 Scale L4 | `code/make_conditions_formal.sh` | 18 个条件全部生成，WP2 检查全部通过 | `~/wp2_local/data/<scene>/v4p/` | — |
| formal-baseline | 2026-12-21 | 83f59d52 | 基线 X（plain，原样输入）在 8 个条件 × 2 场景 × k4、k5 上训练，共 32 次；冻结前不打分 | `code/formal_train_baseline.sh wp4v4p_bundle_20261220e` | 01:30 开始，预计约 4 小时 | `~/wp4v4p/outputs/<scene>/runs/*_k{4,5}_plain` | 待正式计划冻结后打分 |
| formal-baseline-done | 2026-12-21 | cf91a77f | 上一行那批训练跑完 | 同上；记录用 `code/collect_formal_baseline.sh` 拷进 `outputs/formal_baseline/` | 32/32 次训练到第 29999 步，退出码 0，`ok=True`。访问检查全部通过、0 违规，每次豁免 7 条（前缀同试点 GPU 探针：`/opt/open3d-cuda`、`/home/conda/feedstock_root`），没有退出时的竞态行。记录检查、包扫描全部通过，gsplat 缓存没变，都用 bundle e。每次 361–424 s，01:29 开始，05:04 结束。**没有任何打分文件** | `~/wp4v4p/outputs/<scene>/runs/*_k{4,5}_plain` | 待正式计划冻结后打分 |
| formal-prep-k45 | 2026-12-21 | f758eeb6 | k4、k5 上草稿每个选项都需要的另外三组（B3、Robust、Frozen）：匹配缓存；B3 在 8 个条件上逐个解算（在 CPU 上确认抖动判断，草稿 11.1）；Robust 在 3 个抖动条件上解算；Y 包；然后训练 B3、Robust（抖动条件）和 Frozen（Clean、Exposure L5），共约 32 次。冻结前不打分 | `code/formal_prep_k45.sh wp4v4p_bundle_20261220e`（驱动拷到 `~/wp4v4p/outputs/formal/driver/` 再运行，sha256 记在 `commands.log`） | 05:30 左右开始，预计约 4 小时 | `~/wp4v4p/outputs/<scene>/{traj,runs}/*_k{4,5}_*`；`~/wp4v4p/outputs/formal/cpu_check_k45.json` | 待正式计划冻结后打分 |
