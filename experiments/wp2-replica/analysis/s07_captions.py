"""wp2-replica s07: the "Figures" section (EN + ZH) of the result documents (stdlib only). Pattern of WP2 v2
scripts/s12_captions.py.

tables(lang) -> {'figs': [lines]} for the {{T:figs}} placeholder of the s06 templates (s06_build_docs.py). Every number
is taken from figures/data/figure_numbers.json (values read back from the drawn figures) and formatted with fmt();
scripts/figure_asserts.py recomputes each caption number independently and checks the captions in both documents.
"""
import json
import os

H = os.environ.get('S06_H') or os.environ.get('S07_H') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN_PATH = os.path.join(os.environ.get('S07_FIGDIR') or os.path.join(H, 'figures'), 'data', 'figure_numbers.json')
PREFIX = {'en': 'figures/', 'zh': '../figures/'}
SC = ('room0', 'office0')
ARMS = ('fixed', 'so3')
GEOM = ('pose_rot', 'pose_trans')
KINDS = ('pose_rot', 'pose_trans', 'blur', 'exposure')


def fmt(x):
    return format(float(x), '.3g')


def load():
    with open(FN_PATH) as f:
        return json.load(f)


def caption_numbers(fn=None):
    """the numbers the captions print -> {key: value}; figure_asserts.py recomputes every key"""
    fn = fn or load()
    out = {}
    for s in SC:
        for a in ARMS:
            c = fn['curve']['fig_curve_%s_val_%s' % (s, a)]
            out['q_min/%s/%s' % (s, a)] = c['q_min']
            out['qd_min/%s/%s' % (s, a)] = c['qd_min']
            out['n_rep/%s/%s' % (s, a)] = sum(len(x['pts']) for k, v in c['panels'].items() if k.endswith('/a')
                                              for x in v if x['meta']['t'] == 'rep')
        out['n_cells/%s' % s] = len(fn['scores']['fig_scores_%s_val' % s]['cells'])
        vals = {}
        for x in fn['trajectory']['fig_trajectory_%s' % s]['panels']['pose_rot/ate_trans_cm']:
            m = x['meta']
            if m['t'] == 'after' and '_clean_' in m['run']:
                vals[m['run']] = m['value']
        out['clean_so3_ate_after/%s' % s] = sum(vals.values()) / len(vals)
    runs = {t['run'] for r in fn['renders'].values() for t in r['tiles'] if 'run' in t}
    out['n_render_runs'] = len(runs)
    out['n_render_figs'] = len(fn['renders'])
    r0 = next(iter(fn['renders'].values()))
    out['render_err_max_m'] = r0['err_max_m']
    out['render_gt_max_m'] = r0['gt_max_m']
    out['traj_floor'] = fn['trajectory']['fig_trajectory_room0']['floor']
    out['n_v2_files_vs_tum'] = len({p for v in fn['vs_tum'].values() for p in v['v2_sources']})
    out['n_figs'] = len(fn['files'])
    return out


def link(lang, name):
    return '[%s](%s%s)' % (name, PREFIX[lang], name)


def captions(lang, fn=None, N=None):
    """{section name: text}"""
    fn = fn or (None if N is not None else load())
    N = N or caption_numbers(fn)
    L = lambda names: ', '.join(link(lang, n + '.png') for n in names)  # noqa: E731
    curves = ['fig_curve_%s_%s_%s' % (s, sp, a) for s in SC for sp in ('val', 'test') for a in ARMS]
    scores = ['fig_scores_%s_%s' % (s, sp) for s in SC for sp in ('val', 'test')]
    trj = ['fig_trajectory_%s' % s for s in SC]
    vs = ['fig_vs_tum_%s_%s' % (a, sp) for a in ARMS for sp in ('val', 'test')]
    ren = ['fig_renders_%s_val_%s_%s' % (s, a, k) for s in SC for a in ARMS for k in (KINDS if a == 'fixed' else GEOM)]
    q = lambda s, a: fmt(N['q_min/%s/%s' % (s, a)])  # noqa: E731
    qd = lambda s, a: fmt(N['qd_min/%s/%s' % (s, a)])  # noqa: E731
    if lang == 'en':
        return {
            'curves': ('**Criterion curves** (%s). Rows = kinds, columns = (a) SSIM view retention q, (b) PSNR loss ΔPSNR, '
                       '(c) depth view retention qd, against the realized strength (log axis; one marker per repeat, '
                       'n = 2 per level; per split %s / %s repeats for room0 fixed / so3 and %s / %s for office0). Diamonds: the 5 '
                       'clean references, leave-one-out against the other 4. Dashed lines: validation q_min (room0 %s / %s, '
                       'office0 %s / %s for fixed / so3) and qd_min (room0 %s / %s, office0 %s / %s), used unchanged on '
                       'test; 1 dB line and its interpolated crossing in (b). The top axis of (b) gives the derived '
                       'auxiliary axis (level means of d̄ for the pose kinds, mean blur displacement for blur, px). Blur: '
                       'nominal 30 Hz time base (assumption).' % (
                           L(curves), N['n_rep/room0/fixed'], N['n_rep/room0/so3'], N['n_rep/office0/fixed'],
                           N['n_rep/office0/so3'], q('room0', 'fixed'), q('room0', 'so3'), q('office0', 'fixed'),
                           q('office0', 'so3'), qd('room0', 'fixed'), qd('room0', 'so3'), qd('office0', 'fixed'),
                           qd('office0', 'so3'))),
            'scores': ('**Verdict maps** (%s). One cell per (arm, kind, level), %s cells per scene and split: colour = '
                       '(a) verdict of the 2 repeats (hatched = reproducibly poor), text = level and nS/nD/nP; outlines '
                       'mark ℓ_S (dashed), ℓ_D (solid) and the collapse ℓ_P (dotted), primary (aligned) score. Blur: '
                       'nominal 30 Hz time base (assumption).' % (
                           L(scores), N['n_cells/room0'])),
            'trajectory': ('**`so3` trajectories** (%s). ATE and RPE (translation, rotation) of the input poses (open) and '
                           'of the SO3xR3-optimised poses (filled) per `so3` run, log axis; values below %s are drawn at '
                           '%s. The clean references have input ATE 0 and an ATE after optimisation of %s cm (room0) and '
                           '%s cm (office0), mean of 5.' % (
                               L(trj), fmt(N['traj_floor']), fmt(N['traj_floor']),
                               fmt(N['clean_so3_ate_after/room0']), fmt(N['clean_so3_ate_after/office0']))),
            'vs_tum': ('**Replica vs TUM** (%s). ΔPSNR per level (level mean of the realized strength on x, symlog y) for '
                       'Replica room0, office0 and TUM fr3 on the same levels, fr3 also with the levels that v2 added in its densify '
                       'round where it has them (named in the panel title) (left), and fr1 on its own levels (right); '
                       'marker = (a) verdict. The v2 numbers come from the WP2 v2 report tables (%s v2 files, sha256 '
                       'printed under each figure and listed in `refine-logs/s06_v2_sources.sha256`); v2 level rows may '
                       'hold more than 2 repeats. Blur: nominal 30 Hz time base on Replica (assumption). Replica and TUM '
                       'differ in many ways at the same time (Section 8); no difference is attributed to one of them.' % (
                           L(vs), N['n_v2_files_vs_tum'])),
            'renders': ('**Validation renders** (%s; %s figures, %s runs). Representative views V-near / V-mid / V-far: '
                        'GT, the clean reference (k0), the last stable, first degraded and collapse levels of the '
                        'validation (a) verdict, and the strongest level (DECISIONS S07-1); RGB rows and |depth error| '
                        'rows (0–%s m, GT depth 0–%s m). Test renders stay in `sealed/` and are not shown. Blur: nominal '
                        '30 Hz time base (assumption).' % (
                            L(ren), N['n_render_figs'], N['n_render_runs'], fmt(N['render_err_max_m']),
                            fmt(N['render_gt_max_m']))),
        }
    return {
        'curves': ('**判据曲线**（%s）。行 = 扰动种类，列 = (a) SSIM 视角保持率 q、(b) PSNR 损失 ΔPSNR、(c) 深度视角保持率 qd，横轴为'
                   '实测强度（对数轴；每次重复一个点，每档 n = 2；每个划分 room0 fixed / so3 各 %s / %s 次重复，office0 为 %s / %s）。'
                   '菱形：5 个干净参照，各自相对另外 4 个留一。虚线：验证 q_min（fixed / so3：room0 %s / %s，office0 %s / %s）和 '
                   'qd_min（room0 %s / %s，office0 %s / %s），在 test 上原样使用；(b) 中为 1 dB 线及其插值交点。(b) 的上方横轴是派生'
                   '辅助轴（位姿类为 d̄ 的档位均值，blur 为平均模糊位移，px）。blur：名义 30 Hz 时间基准（假设）。' % (
                       L(curves), N['n_rep/room0/fixed'], N['n_rep/room0/so3'], N['n_rep/office0/fixed'],
                       N['n_rep/office0/so3'], q('room0', 'fixed'), q('room0', 'so3'), q('office0', 'fixed'),
                       q('office0', 'so3'), qd('room0', 'fixed'), qd('room0', 'so3'), qd('office0', 'fixed'),
                       qd('office0', 'so3'))),
        'scores': ('**判定图**（%s）。每个 (arm, 种类, 档位) 一格，每个场景和划分 %s 格：颜色 = 2 次重复的 (a) 判定（斜线 = 可复现 '
                   'poor），文字 = 档位和 nS/nD/nP；外框标出 ℓ_S（虚线）、ℓ_D（实线）和 collapse ℓ_P（点线），主分数（对齐）。'
                   'blur：名义 30 Hz 时间基准（假设）。' % (
                       L(scores), N['n_cells/room0'])),
        'trajectory': ('**`so3` 轨迹**（%s）。每个 `so3` run 输入位姿（空心）和 SO3xR3 优化后位姿（实心）的 ATE 与 RPE（平移、旋转），'
                       '对数轴；小于 %s 的值画在 %s。干净参照的输入 ATE 为 0，优化后的 ATE 为 %s cm（room0）和 %s cm（office0），'
                       '5 个的均值。' % (
                           L(trj), fmt(N['traj_floor']), fmt(N['traj_floor']), fmt(N['clean_so3_ate_after/room0']),
                           fmt(N['clean_so3_ate_after/office0']))),
        'vs_tum': ('**Replica 与 TUM 并列**（%s）。每档的 ΔPSNR（横轴为实测强度的档位均值，纵轴 symlog）：左边是同一组档位上的 Replica '
                   'room0、office0 和 TUM fr3（fr3 另含 v2 加密轮加入的档位，如有，档位写在子图标题中），右边是用自己档位的 fr1；点形 = (a) 判定。v2 的数字来自 WP2 v2 的报告表（%s 个 v2 '
                   '文件，sha256 印在每张图下方并列在 `refine-logs/s06_v2_sources.sha256` 中）；v2 的档位行可能有超过 2 次重复。'
                   'blur：Replica 上为名义 30 Hz 时间基准（假设）。Replica 与 TUM 同时在很多方面不同（第 8 节），任何差别都不归因'
                   '到其中某一方面。' % (L(vs), N['n_v2_files_vs_tum'])),
        'renders': ('**验证渲染**（%s；%s 张图，%s 个 run）。代表视角 V-near / V-mid / V-far：GT、干净参照（k0）、验证 (a) 判定的最后'
                    '稳定档、第一个下降档和 collapse 档，以及最强档（DECISIONS S07-1）；RGB 行和 |深度误差| 行（0–%s m，GT 深度 '
                    '0–%s m）。test 渲染留在 `sealed/` 中，不展示。blur：名义 30 Hz 时间基准（假设）。' % (
                        L(ren), N['n_render_figs'], N['n_render_runs'], fmt(N['render_err_max_m']),
                        fmt(N['render_gt_max_m']))),
    }


def tables(lang, fn=None):
    c = captions(lang, fn)
    lines = []
    for k in ('curves', 'scores', 'trajectory', 'vs_tum', 'renders'):
        lines += [c[k], '']
    return {'figs': lines[:-1]}
