"""WP2 v2 s12: figure captions (EN + ZH) for the result documents (stdlib only).

captions(lang) -> {'fig_sec4': text, 'fig_sec6': text, 'fig_sec7': text}; used by s11_build_docs.py for the
{{caption:NAME}} placeholders. Every number is taken from figures/data/figure_numbers.json (the values read back from the
drawn figures) and formatted with fmt(); scripts/figure_asserts.py recomputes each caption number independently
(s11_results_lib + run files) and checks it (plan §11; pilot audit A10).
"""
import json
import os

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN_PATH = os.path.join(H, 'figures', 'data', 'figure_numbers.json')
PREFIX = {'en': 'figures/', 'zh': '../remote-mirror/va/docs/figures/'}
SC = ('fr1', 'fr3')
ARMS = ('fixed', 'so3')
GEOM = ('pose_rot', 'pose_trans', 'drift_scale', 'drift_yaw')


def fmt(x):
    return format(float(x), '.3g')


def caption_numbers(fn=None):
    """the numbers the captions print -> {key: value}; figure_asserts.py recomputes every key"""
    fn = fn or json.load(open(FN_PATH))
    out = {}
    for s in SC:
        for a in ARMS:
            c = fn['curve']['fig_curve_%s_val_%s' % (s, a)]
            out['q_min/%s/%s' % (s, a)] = c['q_min']
            out['qd_min/%s/%s' % (s, a)] = c['qd_min']
            n = 0
            for key, arts in c['panels'].items():
                if key.endswith('/a'):
                    n += sum(len(x['pts']) for x in arts if x['meta']['t'] == 'rep')
            out['n_rep/%s/%s' % (s, a)] = n
        nan = 0
        for sp in ('val', 'test'):
            for a in ARMS:
                c = fn['curve']['fig_curve_%s_%s_%s' % (s, sp, a)]
                na = sum(len(x['pts']) for k, v in c['panels'].items() if k.endswith('/a') for x in v if x['meta']['t'] == 'rep')
                nc = sum(len(x['pts']) for k, v in c['panels'].items() if k.endswith('/c') for x in v if x['meta']['t'] == 'rep')
                nan += na - nc
        out['n_qd_omitted/%s' % s] = nan
        out['n_cells/%s' % s] = len(fn['scores']['fig_scores_%s_val' % s]['cells'])
        tr = fn['trajectory']['fig_trajectory_%s' % s]['panels']
        vals = {}
        for x in tr['pose_rot/ate_trans_cm']:
            m = x['meta']
            if m['t'] == 'after' and '_clean_' in m['run']:
                vals[m['run']] = m['value']
        out['clean_so3_ate_after/%s' % s] = sum(vals.values()) / len(vals)
    for sp in ('val', 'test'):
        J = fn['joint']['fig_joint_fr1_%s' % sp]['panels']
        out['max_abs_I/%s' % sp] = max(abs(p[1]) for v in J.values() for x in v if x['meta']['t'] == 'I' for p in x['pts'])
        out['m_range/%s' % sp] = [x for v in J.values() for x in v if x['meta']['t'] == 'band'][0]['pts'][0][1]
    hosts = {}
    for r in fn['renders'].values():
        for t in r['tiles']:
            if 'host' in t:
                hosts[t['run']] = t['host']
    out['n_render_runs_tool'] = sum(1 for h in hosts.values() if h == 'tool')
    out['n_render_runs_va'] = sum(1 for h in hosts.values() if h == 'va')
    out['n_render_figs'] = len(fn['renders'])
    out['render_err_max_m'] = list(fn['renders'].values())[0]['err_max_m']
    out['render_gt_max_m'] = list(fn['renders'].values())[0]['gt_max_m']
    out['traj_floor'] = fn['trajectory']['fig_trajectory_fr1']['floor']
    return out


def _img(lang, name):
    return '![%s](%s%s.png)' % (name, PREFIX[lang], name)


def _link(lang, name):
    return '[%s](%s%s.png)' % (name, PREFIX[lang], name)


def captions(lang, fn=None, N=None):
    """N: caption numbers (default: caption_numbers(fn)); figure_asserts.py passes its independent recomputation"""
    N = caption_numbers(fn) if N is None else N
    f = lambda k: fmt(N[k])  # noqa: E731
    i = lambda k: '%d' % N[k]  # noqa: E731
    thr = {s: {a: (f('q_min/%s/%s' % (s, a)), f('qd_min/%s/%s' % (s, a))) for a in ARMS} for s in SC}
    curves = '\n\n'.join(_img(lang, 'fig_curve_%s_%s_%s' % (s, sp, a)) for s in SC for sp in ('val', 'test') for a in ARMS)
    scores = '\n\n'.join(_img(lang, 'fig_scores_%s_%s' % (s, sp)) for s in SC for sp in ('val', 'test'))
    rend = ', '.join(_link(lang, 'fig_renders_%s_val_%s_%s' % (s, a, k)) for s in SC for a in ARMS
                     for k in (('pose_rot', 'pose_trans', 'drift_scale', 'drift_yaw', 'blur', 'exposure', 'noise', 'stride')
                               if a == 'fixed' else GEOM))
    traj = '\n\n'.join(_img(lang, 'fig_trajectory_%s' % s) for s in SC)
    joint = '\n\n'.join(_img(lang, 'fig_joint_fr1_%s' % sp) for sp in ('val', 'test'))
    if lang == 'en':
        thr_txt = '; '.join('%s `%s` q_min %s / qd_min %s' % (s, a, thr[s][a][0], thr[s][a][1]) for s in SC for a in ARMS)
        nrep = ', '.join('%s `%s` %s' % (s, a, i('n_rep/%s/%s' % (s, a))) for s in SC for a in ARMS)
        sec4 = (
            '**Figures (Section 4).** PNG files in `figures/` next to this document; every plotted value and every number '
            'in these captions is checked by `scripts/figure_asserts.py` (output `refine-logs/FIGURE_ASSERTS.json`).\n\n'
            + curves + '\n\n'
            '*Criterion curves* (`fig_curve_<scene>_<split>_<arm>.png`): one row per kind, one column per criterion — '
            '(a) SSIM view retention q, (b) ΔPSNR = mean PSNR of the 5 clean references minus the PSNR of the repeat, '
            '(c) depth view retention qd — on the primary score (aligned; for the non-pose kinds identical to unaligned). '
            'One marker per repeat at its realized strength (log axis); in (a) and (c) colour and shape give the '
            "repeat's class (stable, degraded, poor). The line in (b) joins the level means and × marks the interpolated "
            '1 dB crossing. The clean references sit at the "clean" slot as leave-one-out points against the other 4 '
            'references (for (b): mean PSNR of the other 4 minus its own). `so3` panels are relative to the `so3` clean '
            'references. Dashed lines: validation calibration thresholds, used unchanged on test (%s). Repeat markers '
            'per criterion and file (same on both splits): %s; each level of the levels tables appears with its n of '
            '2–4 repeats. Repeats without an evaluable qd are left out of (c): fr1 %s, fr3 %s. For a given kind the x '
            'range and the (b) y range are the same on both scenes, both splits and both arms.\n\n'
            % (thr_txt, nrep, i('n_qd_omitted/fr1'), i('n_qd_omitted/fr3'))
            + scores + '\n\n'
            '*Verdict maps* (`fig_scores_<scene>_<split>.png`): rows = arm and kind, columns = tested levels in '
            'ascending order (value in the unit of the kind); colour = level verdict of (a) on the primary score (blue '
            'reproducibly stable, grey mixed, orange reproducibly degraded, vermillion hatched reproducibly poor); '
            'S/D/P = number of stable, degraded and poor repeats. Dashed outline ℓ_S, solid outline ℓ_D (onset interval '
            '(ℓ_S, ℓ_D]), dotted outline ℓ_P (collapse), drawn outside the ℓ_D outline where both mark the same level. P counts '
            'the repeats classed poor; only a level whose vote is reproducibly poor is hatched. Columns are positions '
            'within a row: the same column holds different strengths for different kinds and is not comparable across '
            'rows. Level cells per figure: fr1 %s, fr3 %s.\n\n'
            % (i('n_cells/fr1'), i('n_cells/fr3'))
            + '*Representative views* (`fig_renders_<scene>_val_<arm>_<kind>.png`, %s files, validation only: the test '
            'renders exist only in `sealed/` and are not opened by any script): rows V-near, V-mid, V-far (RGB, then GT '
            'depth or |depth error|); columns GT, clean reference k0, and the levels last stable ℓ_S, first degraded ℓ_D '
            'and collapse ℓ_P of the validation verdicts (the strongest level when there is no collapse), each with its '
            'smallest successful repeat. Depth error = |rendered − GT| in metres on pixels with GT depth and accumulation '
            '≥ 0.5, colour scale 0–%s m (larger values saturate; grey = not evaluated); GT depth 0–%s m; tiles '
            'downscaled by 2 (box filter). Renders of %s runs were read directly from tool (O17), %s from va; host, path '
            'and sha256 of every render source file, and path and sha256 of every GT frame, are in '
            '`figures/data/figure_numbers.json`. Files: %s.'
            % (i('n_render_figs'), fmt(N['render_err_max_m']), fmt(N['render_gt_max_m']), i('n_render_runs_tool'),
               i('n_render_runs_va'), rend))
        sec6 = (
            '**Figures (Section 6).**\n\n' + traj + '\n\n'
            '*Training-camera trajectories* (`fig_trajectory_<scene>.png`, `so3` arm): rows = pose kinds, columns = ATE '
            'translation (cm), ATE rotation (°), RPE translation (cm), RPE rotation (°); open grey = input poses (before), '
            'filled green = optimised poses (after); one marker per repeat at its realized strength; the 5 `so3` clean '
            'references at the "clean" slot. Log y axis: values below %s (components the kind does not perturb, '
            'numerically zero, and the input-pose RPE translation of the smallest `drift_yaw` levels) are drawn as triangles at %s. Mean ATE translation of the optimised poses of the 5 `so3` '
            'clean references: fr1 %s cm, fr3 %s cm. The trajectory table is the same for validation and test.'
            % (format(N['traj_floor'], 'g'), format(N['traj_floor'], 'g'), f('clean_so3_ate_after/fr1'),
               f('clean_so3_ate_after/fr3')))
        sec7 = (
            '**Figures (Section 7).**\n\n' + joint + '\n\n'
            '*Interaction* (`fig_joint_fr1_<split>.png`): I_0 (circles) and I_1 (squares) for every joint cell (x labels: '
            'the two levels with lo/hi); grey band |I| ≤ m_range = %s. Largest |I_k|: validation %s, test %s; every '
            'point lies inside the band.' % (f('m_range/val'), f('max_abs_I/val'), f('max_abs_I/test')))
    else:
        thr_txt = '；'.join('%s `%s` q_min %s / qd_min %s' % (s, a, thr[s][a][0], thr[s][a][1]) for s in SC for a in ARMS)
        nrep = '，'.join('%s `%s` %s' % (s, a, i('n_rep/%s/%s' % (s, a))) for s in SC for a in ARMS)
        sec4 = (
            '**图（第 4 节）。** PNG 文件在 `remote-mirror/va/docs/figures/`（= va `wp2v2/docs/figures/`）；图中每个画出的值和图注里'
            '每个数字都由 `scripts/figure_asserts.py` 核对（输出 `refine-logs/FIGURE_ASSERTS.json`）。\n\n'
            + curves + '\n\n'
            '*判据曲线*（`fig_curve_<scene>_<split>_<arm>.png`）：每行一种扰动，每列一种判据——(a) SSIM 视角保留率 q，'
            '(b) ΔPSNR = 5 个干净参照的平均 PSNR 减去该重复的 PSNR，(c) 深度视角保留率 qd——用主分数（对齐；非位姿类与未对齐相同）。'
            '每个重复一个点，横轴为实测强度（对数轴）；(a)(c) 中颜色和形状表示该重复的类别（stable、degraded、poor）。'
            '(b) 中的折线连接各档均值，× 是插值得到的 1 dB 交点。干净参照画在"clean"位置，是相对其余 4 个参照的 leave-one-out 点'
            '（(b) 中为其余 4 个的平均 PSNR 减去它自己的）。`so3` 面板相对 `so3` 干净参照。虚线：val 校准阈值，test 上原样使用（%s）。'
            '每个文件每种判据的重复点数（两个划分相同）：%s；levels 表中每个档位都出现，n 为 2–4 次重复。'
            'qd 不可评估的重复不画进 (c)：fr1 %s 个，fr3 %s 个。同一种扰动在两个场景、两个划分、两个组上的横轴范围和 (b) 纵轴范围相同。\n\n'
            % (thr_txt, nrep, i('n_qd_omitted/fr1'), i('n_qd_omitted/fr3'))
            + scores + '\n\n'
            '*判定图*（`fig_scores_<scene>_<split>.png`）：行 = 组和扰动种类，列 = 按升序排列的已测档位（数值用该种类的单位）；'
            '颜色 = 主分数上 (a) 的档位判定（蓝 reproducibly stable，灰 mixed，橙 reproducibly degraded，朱红斜线 reproducibly poor）；'
            'S/D/P = stable、degraded、poor 重复的个数。虚线框 ℓ_S，实线框 ℓ_D（onset 区间 (ℓ_S, ℓ_D]），点线框 ℓ_P（collapse；与 ℓ_D 是同一档时画在 ℓ_D 框外侧）。'
            'P 是被判为 poor 的重复个数；只有投票为 reproducibly poor 的档位才画斜线。列只是行内的位置：同一列在不同种类上是不同的强度，'
            '不能跨行比较。每张图的档位格数：fr1 %s，fr3 %s。\n\n' % (i('n_cells/fr1'), i('n_cells/fr3'))
            + '*代表视角*（`fig_renders_<scene>_val_<arm>_<kind>.png`，%s 个文件，只有 val：test 渲染只在 `sealed/` 里，任何脚本都不打开）：'
            '行为 V-near、V-mid、V-far（RGB，然后是 GT 深度或 |深度误差|）；列为 GT、干净参照 k0，以及 val 判定的最后稳定档 ℓ_S、'
            '第一个下降档 ℓ_D 和 collapse 档 ℓ_P（没有 collapse 时用最强档），每档用编号最小的成功重复。深度误差 = |渲染 − GT|（米），'
            '只在有 GT 深度且 accumulation ≥ 0.5 的像素上，色标 0–%s m（更大的值饱和；灰色 = 不评估）；GT 深度 0–%s m；'
            '图块缩小 2 倍（box 滤波）。其中 %s 个 run 的渲染直接从 tool 读取（O17），%s 个来自 va；每个渲染源文件的主机、路径和 sha256，'
            '以及每个 GT 帧的路径和 sha256，都在 `figures/data/figure_numbers.json`。文件：%s。'
            % (i('n_render_figs'), fmt(N['render_err_max_m']), fmt(N['render_gt_max_m']), i('n_render_runs_tool'),
               i('n_render_runs_va'), rend))
        sec6 = (
            '**图（第 6 节）。**\n\n' + traj + '\n\n'
            '*训练相机轨迹*（`fig_trajectory_<scene>.png`，`so3` 组）：行 = 位姿类扰动，列 = ATE 平移（cm）、ATE 旋转（°）、'
            'RPE 平移（cm）、RPE 旋转（°）；空心灰点 = 输入位姿（优化前），实心绿点 = 优化后位姿；每个重复一个点，横轴为实测强度；'
            '5 个 `so3` 干净参照画在"clean"位置。纵轴为对数轴：低于 %s 的值（该种类不扰动的分量，数值上为零；以及最小几档 `drift_yaw` 输入位姿的 RPE 平移）画成 %s 处的三角形。'
            '5 个 `so3` 干净参照优化后位姿的平均 ATE 平移：fr1 %s cm，fr3 %s cm。轨迹表对 val 和 test 是同一个。'
            % (format(N['traj_floor'], 'g'), format(N['traj_floor'], 'g'), f('clean_so3_ate_after/fr1'),
               f('clean_so3_ate_after/fr3')))
        sec7 = (
            '**图（第 7 节）。**\n\n' + joint + '\n\n'
            '*交互*（`fig_joint_fr1_<split>.png`）：每个联合格子的 I_0（圆）和 I_1（方块）（横轴标签：两个档位及 lo/hi）；'
            '灰带 |I| ≤ m_range = %s。最大 |I_k|：val %s，test %s；所有点都在灰带内。'
            % (f('m_range/val'), f('max_abs_I/val'), f('max_abs_I/test')))
    return {'fig_sec4': sec4, 'fig_sec6': sec6, 'fig_sec7': sec7}
