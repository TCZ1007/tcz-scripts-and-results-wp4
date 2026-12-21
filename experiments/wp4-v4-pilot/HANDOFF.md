# Handoff: WP4 第四轮（位姿 + 曝光），2026-12-21 下午（k4/k5 中期分数已出；B3s 在 k4/k5 上训练中）
仓库 `F:\ETH\Vision Algorithm\scripts-and-results`，**分支 `wp4-v4-pilot`**：2026-12-21 起推送到用户自己的公开仓库 `TCZ1007/tcz-scripts-and-results-wp4`（远端名 `personal`，本地分支跟踪它；用户确认公开）。组织仓库 `origin`（`Towards-Robuster-3DGS/scripts-and-results`）没有写权限、fork 也失败，没有推送，从 `main` 的 `781c14fa` 分出。上一版交接记录在提交 `f66a8af1` 里。

## Goal
VAMR 课程项目 "Degradation-Aware 3DGS for Robotic Mapping"，2027-01-04 23:59（苏黎世时间）发邮件提交给 Rong Zou 和 Roberto Pellerito。任务书要求的退化：位姿 jitter、drift、曝光变化、运动模糊。WP4 要求"一种轻量校正，评估效果和计算代价"。
试点用最少的训练定下最终的 WP4 方案；试点数据不写进报告。之后做 3 个种子、多档位的正式实验，再写报告。

## State
- **最新（2026-12-21 下午）**：
  - 第 11 节已冻结（打分标准和判定规则）。k4、k5 的 X、B3、Robust、Frozen、E1 共 88 次已打中期分数（两个种子，不下结论）：`README_METHODS.md` §10，`outputs/formal_interim/`。
  - 曝光组：第 13 节的渲染测光探针在 k3 上通过；第 15 节（用户同意）规定曝光组按 Frozen-P 对 X-N 判定，同时报告 N。k4、k5 上 8 个配对全正：Clean +0.18 / +0.18 dB，Exposure L5 +0.97 / +2.28 dB。这两个种子是事后的，k6 是第一个没看过的种子。
  - 位姿组：第 14 / 14.1 节的 CPU 初筛（按抖动分量加权的先验）V1、V3 通过，V2 不通过（`outputs/b3_prior_screen/`）。第 16 节把 V3 作为 **B3s** 带上 GPU（bundle `wp4v4p_bundle_20261221f`，`code/formal_b3s_k45.sh`，32 / 32 通过检查，12 次训练、打分都成功）。结果：B3s − B3 在 Translation L5 +0.66 / +0.94、Mixed +1.25 / +0.01、Rotation L5 −0.00 / −0.48 dB；按第 16 节**不替换 B3**（条件 (i) 因 Rotation L5 fr3 不满足），作为事后变体报告。
  - 暂缓：机器人数据集 pioneer_slam3（用户："先放着"）；档位细扫（用户："先不用"）；k6 在方法定下来后补。
  - 给组员的方法说明：`README_METHODS.md`（已推送到 `personal`）。
- **GPU 试点已经按冻结规则做完**（`FROZEN_RULES_v4_pose.md` 第 9 节，冻结于 `e6ebb227`；结果写在第 10 节和 `EXPERIMENTS.md`）。14 次训练，全部训练、访问检查、打分通过。
- **用户的工作方式（2026-12-21）**：调研报告或分析里的建议，我认同的直接采纳，不认同的、或觉得用户某个决定理由不成立的，拿出来讨论；不要逐条等批准。
- 用户睡前说："如果你有问题就先自己解决或者做抉择，不用等我的答复"。夜里自己做的决定和偏差都列在下面 "Decisions" 里，**需要用户过目**。
- **正式实验的计划已写成草稿**（`FROZEN_RULES_v4_pose.md` 第 11 节，未冻结，等用户审）。
- **冻结前的准备**（夜里自己决定的，见 Decisions 7）：k4、k5 的条件已生成并检查通过；基线 X（plain，原样输入）在 8 个条件 × 2 场景 × k4、k5 上的 32 次训练**已完成**（01:29–05:04，`code/formal_train_baseline.sh`）：全部到第 29999 步、访问检查 0 违规（每次豁免同样的 7 条）、记录检查通过。**只训不打分**，冻结前没有任何画质数字。运行记录在 `outputs/formal_baseline/`。
- **k4、k5 的 B3、Robust、Frozen 也已训练完**（Decisions 8，05:10–09:20，`code/formal_prep_k45.sh`）：44 次解算、32 次训练全部通过，同样不打分；抖动判断在 k4、k5 的 32 个格子上全部判对。记录在 `outputs/formal_prep_k45/`。**草稿计划的 96 次里已训练 64 次**，剩第三个种子的 32 次。
- **用户 2026-12-21 上午的意见**：干净数据上掉一点、但高档退化上明显变好的修正，也值得做实验、写进报告。据此提议（**待用户确认**）：把 E1 作为"代价和收益一起报告"的一组加进正式计划（标"事后"），完整版是 5 个无抖动条件 × 2 场景 × 3 种子 = 30 次，精简版是 Clean、Scale L4、Yaw L4 共 18 次；另加 Robust 在 Clean 上 6 次，让"B3 不伤干净数据、Robust 伤"在本轮设置下也有数字。

## 试点结果（种子 k3，验证集，判定只用 N = 与 WP2 一致的打分）
| 组 | 比较 | fr1 | fr3 | 判定 |
|---|---|---|---|---|
| P1 | Frozen − plain，Exposure L5 | +0.10 dB | +1.90 dB | 不下结论 |
| P1 | Frozen − plain，Clean | −1.61 dB | −1.59 dB | 不保持 → **Frozen 不采用，E\* = plain** |
| P2 | B3 − Robust，Mixed（plain 建图） | +0.58 dB | +0.54 dB | **采用 B3** |
| P3a | E1 − B3，Clean（plain 建图） | −0.29 dB | −0.77 dB | **E1 不采用**，P3b 不跑 |

- 绝对值（N，dB）：fr1 Clean plain 22.34 / Frozen 20.73，Exposure plain 20.48 / Frozen 20.59，Mixed Robust 18.17 / B3 18.75，Clean E1 22.04；fr3 依次 23.25 / 21.66，19.71 / 21.61，19.80 / 20.33，22.49。
- 额外打分（不参与判定）：Clean 上 Frozen 用按时间插值（I）或平滑（S）的增益，比 plain 高 0.2–0.4 dB，说明 Clean 上的 1.6 dB 损失来自中性渲染，不是地图本身。Exposure L5 上 I 只有 17.0 / 18.3 dB（注入的逐帧增益被带到干净的留出帧上），S 与 N 相当（20.40 / 21.61），只有用评测端真值的 I−inj 到 22.43 / 23.40 dB。
- 第 9.9 节写规则时的预测全部应验：Frozen 在 Clean 上不保持；B3 约 +0.6 dB；E1 在 fr3 Clean 上约 −0.76 dB。
- **带进正式实验**：主方法 B3（抖动判断，有抖动用重投影精修的位姿图，否则原样输入），plain 建图；不设 drift 修正、不设曝光修正；Frozen 作为负结果报告。
- 9.7 CPU 检查：抖动判断在 Exposure L5、Blur 上都判"无抖动"；记了一笔：fr1 Blur 上 E1 输出与它的 Clean 输出差 0.110 cm（> 0.1 cm，E1 已不进正式实验，只作记录）。
- 本地复现第三轮：Clean 输入位姿逐位相同；Mixed k3 差 1.1·10⁻¹⁶；匹配缓存只有像素坐标差 ≤ 0.0011 px（OpenCV 版本）；Mixed 上 Robust 轨迹与第三轮差 ≤ 5·10⁻⁸ m。
- 代价（本机 RTX 5070 Ti Laptop）：训练每次 402–467 s，打分约 12 s；B3 解算约 35 s（CPU，含匹配缓存复用），E1 82–260 s。

## Decisions（夜里自己做的，需要用户过目）
1. **Clean 条件在本机重新生成**（组 `v4p`）。WP2 原有的 `conditions/<scene>_clean` 是从主机 forge 拷来的：文件哈希与 WP2 清单一致，但只读属性丢了，点云在本机重建后不逐字节相同，所以 WP2 检查不通过。重新生成后 10 个条件全部通过。打包时点云总是重建（第三轮 N8），所以不影响结果。
2. **fr3 原始元数据的路径**：WP2 生成器要在 `~/wp1/data/tum/<序列>` 找 `groundtruth.txt`、`rgb.txt`，本机没有；建了一个链接，指向 WP2 场景目录本来就链接的 `~/Towards_Robuster_3DGS/data/raw/tum/<序列>`，两个文件的 sha256 与 WP2 记录一致。
3. **沙箱适配本机环境**（`sandbox_v3.py`）：设 `PYTHONHOME`（Python 3.11 否则会去 env 的上级目录找 `python311.zip`，sys.path 不变）；只读挂载 `splatfacto-w` 插件的代码目录（nerfstudio 启动时会导入所有已注册插件）。
4. **访问检查器放宽两处**（`check_access.py`，都有单元测试，每次都在 check.json 里列出）：
   - 编译在第三方程序里的构建期路径（`/opt/open3d-cuda`、`/home/conda/feedstock_root`）的 ENOENT 探测，只在本机不存在该路径时豁免；
   - strace 6.19 在进程退出时把卡在系统调用里的线程打成 `???( <unfinished ...>`，只在该线程下一行就是退出时接受。
   这两处都不改变沙箱本身（未挂载的文件仍然读不到）。第三轮的威胁模型就是"沙箱是保证，日志是记录"。
5. **打分端环境**：第一次打分因为没激活 conda（没有 nvcc），gsplat 加载失败；`run_pilot.sh` 改为先 `conda activate r3dgs-sfw`，再把 `TORCH_EXTENSIONS_DIR` 固定到校验过的只读副本（第三轮同样做法）。那一次只重新打分，没有重训。
6. **防止空闲睡眠**：机器在插电时 60 分钟空闲会睡眠。GPU 队列运行期间用 `code/keep_awake.ps1`（`SetThreadExecutionState`）请求不睡眠，队列结束即停；没有改任何电源设置。
7. **正式实验的基线先训练、不打分**：试点结束后 GPU 空着。任何正式计划都需要基线 X 的 k4、k5，所以先训练这 32 次；第 11 节冻结之前不打分，所以不违反"先定规则、后看数据"。如果用户改了计划（比如种子），这些训练可以不用。
8. **基线跑完后，接着准备 k4、k5 的 B3、Robust、Frozen**（05:30 左右开始，`code/formal_prep_k45.sh`，约 4 小时）：草稿的两种种子选项都含 k4、k5，这三组在草稿里都有。先在 CPU 上逐个条件、逐个种子跑 B3 的抖动判断（草稿 11.1），Robust 只在 3 个抖动条件上；然后训练，**同样不打分**，Frozen 排在最后。如果 B3 在没有注入抖动的条件上判"有抖动"，只记一笔、不训练那一次，留给用户。如果用户决定不报告 Frozen，最后 8 次可以停掉。

## Next steps
**当前（2026-12-21 下午）**：
1. B3s 已打分、已按第 16 节判定（不替换 B3）。待用户定：是否补"里程计式漂移"或"抖动 + 漂移"组合条件；"只锁旋转"的 B3s 变体只能在 k6 上确认。
2. 方法定下来后：k6 的条件、解算、训练（主方法和对照都要；第 15、16 节要求 k6 方向相同），然后按第 11 节判定，test 只评一次。
3. 报告和网站。

以下是上午的旧列表，留作记录：
1. **用户过目**上面的结果和 Decisions，回答下面的 Open questions。
2. **用户审第 11 节草稿**（种子 k4–k6 还是 k3–k5；要不要档位细扫），改完后冻结并单独提交。
3. 冻结后：生成还缺的条件（k6 或 k3）；B3、Robust 的解算和 Y 包（同试点）；训练其余的 run；按第 11 节判定；test 只评一次。全部约 96 次训练（每次约 6–7.5 分钟），其中 64 次已训练（k4、k5 的 X、B3、Robust、Frozen；第 11 节冻结时要把"这 64 次在冻结前训练、未打分"写进去）。如果加 E1 和 Robust Clean，另加 36 次（或精简版 24 次）。
4. 补 WP3 伪影分析；更新报告和网站。

## Open questions（给用户）
- 试点结论意味着 WP4 的方法只修抖动；drift 和曝光都没有修（E1、Frozen 作为负结果）。这样交付可以吗？还是要在正式实验前再试别的思路（会是新的事后探索，要另写规则）？
- 曝光：按 WP2 的打分 Frozen 不采用；额外打分显示地图本身更好。报告里是否把 I / S 作为补充结果一起报告？**用户 2026-12-21：有价值的话可以提。**
- 档位细扫：**用户 2026-12-21：先不用。** 第三个种子（k6 或 k3）还没定。
- 是否把 E1（完整版 30 次或精简版 18 次）和 Robust 的 Clean（6 次）加进第 11 节草稿（见 State 最后一条），再一起冻结？**用户 2026-12-21："E1 先不管，等我把东西理清再 launch training"。** 同日稍后用户改为："现在真的没有东西在跑的话可以不闲着跑 E1"。据此 09:55 左右开始 E1 的 k4、k5（5 个无抖动条件，约 20 次训练，不打分，`code/formal_prep_e1_k45.sh`，事后）。其他新训练（第三个种子）仍等用户决定。
- 上面 Decisions 1–8 是否认可？
- 第 11 节草稿：第三个种子用 k6（建议，独立于试点）还是 k3（档位细扫已答：先不用）。**用户 2026-12-21："第三个种子先不用；现在还在确定最终的 WP4，更 rigorous 或展示数据真实性的实验放在末尾。"** 所以不跑第三个种子。用户随后同意：先冻结第 11 节的打分标准和判定规则（方法集合和种子不冻结；冻结后仍可重新打分），再给 k4、k5 打分，作中期报告；k6 放到最后补。第 11 节 2026-12-21 中午冻结。
- 用户 2026-12-21 提出的新方向（待定优先级）：其他数据集（机器人数据，例如 TUM fr2 pioneer）；利用运动连续性（相邻位姿在物理范围内）的修正或更真实的退化。
- 是否推送、推到哪个分支：**已解决（2026-12-21）**，推送到用户的公开仓库 `personal`。
- 两份过时的说明：队友写的 `README.md` 还写着"`s00_diag.py` 还没写"（队友的文件，没动）；`C:\Users\TCZ\Downloads\WP4_诊断_README.md` 是早期版本。

## Key constants and settings
- 冻结规则：第 1–6 节（CPU 阶段）、第 8 节修订 1、第 9 节 GPU 试点规则（单种子："采用" 两场景都 ≥ +0.5 dB，"不采用" 任一场景 < −0.3 dB，"保持" 两场景都 ≥ −0.3 dB）。
- 位姿图、匹配、回环、drift 模型的参数见第 2、3 节（与上一版交接相同）；B3 / E1 的沙箱实现在 bundle 的 `robust3dgs/v4p/`，与 CPU 脚本对照全部通过（`code/checks/check_v4p_port.py`）。
- 档位：Rotation L5 7.34° / 4.44°，Translation L5 7.46 / 12.6 cm，Mixed 2° + 3 cm，Scale L4 1.62 / 1.15 %，Yaw L4 0.165 / 0.0981 °/m，Exposure L5 1.27 / 1.19 EV，Blur 0.032 / 0.0321 s（fr1 / fr3）。

## Environment
- WSL Ubuntu，用户 `devcontainers`；conda 环境 `r3dgs-sfw`；GPU RTX 5070 Ti Laptop 12 GB；strace 6.19、bwrap 0.11.1 已装。
- 代码：`experiments/wp4-v4-pilot/code/overlay`（对第三轮 bundle d 的改动）由 `code/build_bundle.sh <名字>` 组装到 `~/wp4v4p/code/<名字>`；试点全部用 `wp4v4p_bundle_20261220e`。
- 数据和输出：`~/wp4v4p/`（`data/pkg`、`outputs/`、只读缓存 `.torch_extensions`、`.torch_hub` 及其清单）；WP2 条件在 `~/wp2_local/data/<scene>/v4p/` 和 `conditions/`；失败尝试留在 `~/wp4v4p/attempts/`。
- 命令：`bash code/run_pilot.sh <bundle> <packages|probes|caches|solves|cpucheck|ypkgs|run P1|decide P1|status>`；`bash code/gpu_queue.sh <bundle> [停止文件]`；`code/collect_results.sh` 把试点（k3）的小结果文件拷进仓库 `outputs/gpu_pilot/`（如果正式实验用 k3，要再区分）；`bash code/formal_train_baseline.sh <bundle> [停止文件]` 训练 k4、k5 的基线；`code/collect_formal_baseline.sh` 把基线的运行记录拷进 `outputs/formal_baseline/`；`bash code/formal_prep_k45.sh <bundle> [停止文件] [起始步骤]` 做 k4、k5 的 B3、Robust、Frozen（解算、CPU 确认、Y 包、训练，不打分；驱动先拷到 `~/wp4v4p/outputs/formal/driver/` 再运行）；`code/collect_formal_prep_k45.sh` 把它的记录拷进 `outputs/formal_prep_k45/`。
- 电源：High performance，插电 60 分钟空闲睡眠，合盖休眠；P: 页面文件已加载（跑 GPU 前查 `Get-CimInstance Win32_PageFileUsage`）。

## Pitfalls（流程上踩过的坑）
- 写规则后，先拿已知格子检查规则能不能被满足（这次第 9.9 节做了，预测全部应验）。
- 方法内部的任何条件都不能读参考位姿；事后的探索必须标成"事后"。
- PowerShell 调 `wsl.exe` 时复杂引号会被改写：把命令写进脚本文件再执行。
- 不要在 bash 脚本运行时编辑它（bash 边读边执行，会读到错位的行）。
- 宿主侧打分要先激活 conda 环境（nvcc、CUDA_HOME），并把 `TORCH_EXTENSIONS_DIR` 指到校验过的只读副本。
- 访问检查是"失败也算"的严格检查：新环境里先跑反向对照和 GPU 探针。
- Windows 工作区的文件是 CRLF：bundle 拷到 WSL 时转成 LF 并对照清单（`build_bundle.sh` 已做）；`code/` 和 `*.sh` 已用 `.gitattributes` 固定为 LF。

## Key files
- `FROZEN_RULES_v4_pose.md`：规则（1–6、8、9 节）和结果（7、10 节）。
- `EXPERIMENTS.md`：每一步的记录（只追加）。
- `README_METHODS.md`：B3、E1、E1-dz 和对照方法的实现说明（算法、代码路径、数据路径、怎么跑、中期结果），给组员看。
- `outputs/gpu_pilot/`：试点的判定（`decision_P1/P2/P3a.{json,md}`）、`cpu_check.json`、`repro_check.json`、每次运行的小结果文件。
- `outputs/formal_baseline/`：k4、k5 基线 32 次训练的记录（`run_meta`、`cost`、`record_check`、`access_check`）和队列日志；没有打分文件。
- `outputs/formal_prep_k45/`：k4、k5 的 B3、Robust、Frozen 32 次训练和 44 次解算的记录、`cpu_check_k45.json`（抖动判断逐格结果）、日志；没有打分文件。
- `code/`：overlay、构建、条件生成、缓存、试点驱动（overlay 里的 `formal_v4p/pilot.py`）、检查脚本。
- `reports/`、`research_notes/`：三份调研报告和笔记（上一轮会话）。
