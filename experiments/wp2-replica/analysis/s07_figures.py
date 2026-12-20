"""wp2-replica s07: all figures of plan §11 s07 row (PNG) + figures/data/figure_numbers.json. Adapted copy of WP2 v2
scripts/s12_figures.py (s07, 2026-12-06): Replica scenes/kinds, va only, no joint figure; new: derived auxiliary axis
(d̄ / blur displacement, px) on the (b) panels of fig_curve, and fig_vs_tum_<arm>_<split> (Replica vs TUM fr3 / fr1,
v2 report tables, sha256 in the figure and figure_numbers.json). Run: ../wp2-v2-degradations/.venv-fig/bin/python
scripts/s07_figures.py (read-only use of that venv). Original docstring:
WP2 v2 s12: all figures of plan §11 (PNG) + figures/data/figure_numbers.json.

  .venv-fig/bin/python scripts/s12_figures.py          (matplotlib 3.11.2, numpy 2.5.5, pillow 13.0.0; CPU only)

Inputs: only the s11-locked report tables in remote-mirror/va/outputs/ (s12_figlib) and, for fig_renders_*, the
validation representative-view renders + GT frames fetched read-only by s12_fetch_renders.py (.fig_cache/, with host,
remote path and sha256 in fetch_manifest.json). Nothing is re-scored; no verdict, threshold or run set is changed.

Figures (figures/):
  fig_curve_<scene>_<split>_<arm>.png   rows = kinds, columns = criteria (a) q, (b) ΔPSNR, (c) qd; one marker per repeat at
                                        its realized strength; clean refs leave-one-out (4 refs) at the 'clean' slot
  fig_scores_<scene>_<split>.png        per (arm, kind) and level: verdict (stable/mixed/degraded/poor), nS/nD/nP,
                                        onset interval (ℓ_S, ℓ_D] and collapse ℓ_P (primary score)
  fig_trajectory_<scene>.png            so3 arm: ATE/RPE of the input poses vs the optimised poses per repeat
  fig_joint_fr1_<split>.png             I_0, I_1 per joint cell with the ±m_range band
  fig_renders_<scene>_val_<arm>_<kind>.png   GT | clean | last stable | first degraded | collapse/strongest, RGB and
                                        |depth error| for V-near/V-mid/V-far (validation only: test renders are sealed)
figure_numbers.json: every plotted value read back from the drawn artists (matplotlib offsets / patch data) or, for the
render grids, the tile boxes and their source files; checked by scripts/figure_asserts.py.
"""
import json
import math
import os
import sys
sys.dont_write_bytecode = True          # s08 (audit A12): no __pycache__ from the v2 venv run

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s07_figlib as F  # noqa: E402
import s06_common as SC6  # noqa: E402  (v2 report tables for fig_vs_tum; same readers as the s06 tables T1–T6)

DPI = 200
matplotlib.rcParams.update({
    'font.size': 9, 'font.family': 'serif', 'font.serif': ['DejaVu Serif'], 'axes.labelsize': 9, 'xtick.labelsize': 8,
    'ytick.labelsize': 8, 'legend.fontsize': 8, 'savefig.dpi': DPI, 'axes.spines.top': False,
    'axes.spines.right': False, 'mathtext.fontset': 'dejavuserif', 'svg.hashsalt': 's07', 'path.simplify': False})
# Okabe-Ito (colour-blind safe); classes also differ by marker shape
C = {'stable': '#0072B2', 'degraded': '#E69F00', 'poor': '#D55E00', 'mixed': '#BBBBBB', 'missing': '#FFFFFF',
     'clean': '#000000', 'b': '#555555', 'before': '#999999', 'after': '#009E73', 'I0': '#0072B2', 'I1': '#CC79A7'}
MK = {'stable': 'o', 'degraded': 's', 'poor': 'v'}
AUX_KEY = {'pose_rot': 'd̄', 'pose_trans': 'd̄', 'blur': 'blur displacement'}
FLOOR = 1e-4                                                         # trajectory log-axis floor (values below drawn there)
NUM = {'files': {}, 'curve': {}, 'scores': {}, 'trajectory': {}, 'renders': {}, 'vs_tum': {}, 'limits': {}}
os.makedirs(os.path.join(F.FIGDIR, 'data'), exist_ok=True)


def save(fig, name):
    p = os.path.join(F.FIGDIR, name + '.png')
    fig.savefig(p, dpi=DPI, bbox_inches='tight', pad_inches=0.05, metadata={'Software': None})
    plt.close(fig)
    NUM['files'][name + '.png'] = F.sha256(p)
    print('wrote', p)


def gid(**kw):
    return json.dumps(kw, sort_keys=True)


def readback(ax):
    """every scatter collection / line with a JSON gid -> [(meta, [[x, y], ...])]"""
    out = []
    for a in list(ax.collections) + list(ax.lines):
        g = a.get_gid()
        if not g:
            continue
        if hasattr(a, 'get_offsets') and not hasattr(a, 'get_xdata'):
            pts = np.asarray(a.get_offsets(), dtype=float).tolist()
        else:
            pts = [[float(x), float(y)] for x, y in zip(a.get_xdata(), a.get_ydata())]
        out.append((json.loads(g), pts))
    out.append(({'t': 'lims', 'xscale': ax.get_xscale(), 'yscale': ax.get_yscale()},
                [list(map(float, ax.get_xlim())), list(map(float, ax.get_ylim()))]))
    return out


# --------------------------------------------------------------------------------------------- data
LV = {(s, sp): F.levels(s, sp) for s in F.SCENES for sp in ('val', 'test')}
OC = {(s, sp): F.onset(s, sp) for s in F.SCENES for sp in ('val', 'test')}
PV = {(s, sp): F.per_view(s, sp) for s in F.SCENES for sp in ('val', 'test')}
SV = {(s, sp): F.scores(s, sp) for s in F.SCENES for sp in ('val', 'test')}


def clean_stats(scene, split, arm):
    """per clean ref c: q_LOO, ΔPSNR_LOO = mean_{r≠c} PSNR_r - PSNR_c, qd_LOO; plus mean clean PSNR (5 refs). From the
    per-view table (primary score); q/qd rules of plan §6.2/§6.7 (4-reference sets)."""
    pv = PV[(scene, split)]
    ids = [F.run_id(scene, 'clean', None, k, arm) for k in range(5)]
    views = sorted(pv[ids[0]])
    T = [pv[r] for r in ids]

    def fin(x):
        return x is not None and math.isfinite(x)
    psnr = [float(np.mean([t[v]['psnr'] for v in views])) for t in T]
    out = []
    excl = [v for v in views if any(not fin(t[v]['mae']) or not fin(t[v]['cov']) for t in T)]
    dviews = [v for v in views if v not in excl]
    for c in range(5):
        ref = [T[r] for r in range(5) if r != c]
        q = sum(1 for v in views if T[c][v]['ssim'] >= min(t[v]['ssim'] for t in ref)) / len(views)
        qd = (sum(1 for v in dviews if fin(T[c][v]['mae']) and T[c][v]['mae'] <= max(t[v]['mae'] for t in ref)
                  and T[c][v]['cov'] >= min(t[v]['cov'] for t in ref)) / len(dviews)) if dviews else float('nan')
        dps = float(np.mean([psnr[r] for r in range(5) if r != c])) - psnr[c]
        out.append({'run_id': ids[c], 'q': q, 'dpsnr': dps, 'qd': qd})
    return out, float(np.mean(psnr))


def thr(scene, split, arm):
    return SV[(scene, split)]['thresholds_used']['%s/%s' % (arm, F.PRIMARY)]


# shared axis limits: same kind -> same x range (realized) and same (b) y range for both scenes, splits and arms
XL, YB = {}, {}
for kind in F.KINDS:
    xs, ys = [], []
    for s in F.SCENES:
        for sp in ('val', 'test'):
            for arm in F.ARM_KINDS:
                for r in LV[(s, sp)].get((arm, kind), []):
                    xs += r['realized']
                    cs, cm = clean_stats(s, sp, arm)
                    ys += [cm - p for p in r['psnr']] + [x['dpsnr'] for x in cs]
    lo, hi = min(xs), max(xs)
    XL[kind] = {'xlim': [lo / 30.0, hi * 2.0], 'clean_x': lo / 12.0, 'sep_x': lo / 3.5, 'tick_min': lo / 1.8}
    YB[kind] = [min(-0.5, min(ys) - 0.3), max(1.5, max(ys) * 1.08 + 0.3)]   # 1 dB line always inside
NUM['limits'] = {'x': XL, 'b_y': YB}


def kind_xaxis(ax, kind, label=True):
    x = XL[kind]
    ax.set_xscale('log')
    ax.set_xlim(*x['xlim'])
    ax.axvline(x['sep_x'], color='#DDDDDD', lw=0.8, zorder=0)
    ticks = [t for t in ax.get_xticks() if x['tick_min'] <= t <= x['xlim'][1]]
    ax.set_xticks([x['clean_x']] + ticks)
    ax.set_xticklabels(['clean'] + ['%g' % t for t in ticks])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    if label:
        ax.set_xlabel('realized %s (%s)' % (kind, F.UNIT[kind]))


# --------------------------------------------------------------------------------------------- fig_curve
def fig_curve(scene, split, arm):
    kinds = F.ARM_KINDS[arm]
    H_IN = 2.55 * len(kinds) + 1.5
    fig, axs = plt.subplots(len(kinds), 3, figsize=(11, H_IN), squeeze=False)
    T = thr(scene, split, arm)
    cs, cmean = clean_stats(scene, split, arm)
    rec, aux_rec = {}, {}
    for i, kind in enumerate(kinds):
        L = LV[(scene, split)][(arm, kind)]
        oc = OC[(scene, split)][(arm, kind)]
        cx = XL[kind]['clean_x']
        for j, crit in enumerate(('a', 'b', 'c')):
            ax = axs[i][j]
            kind_xaxis(ax, kind)
            for r in L:
                for idx, (k, x) in enumerate(zip(r['k_ok'], r['realized'])):
                    if crit == 'a':
                        cls = 'poor' if r['poor_flags'][idx] else r['classes'][idx]
                        y, col, m = r['q'][idx], C[cls], MK[cls]
                    elif crit == 'b':
                        cls, y, col, m = 'repeat', cmean - r['psnr'][idx], C['b'], 'o'
                    else:
                        y = r['qd'][idx]
                        if y is None or not math.isfinite(y):
                            continue
                        cls = r['depth_classes'][idx]
                        col, m = C[cls], MK[cls]
                    ax.scatter([x], [y], s=16, marker=m, facecolor=col, edgecolor='k', lw=0.3, zorder=3,
                               gid=gid(t='rep', level=r['level'], k=k, cls=cls))
            # level means (b: the plan §6.6 ΔPSNR(ℓ) = clean mean - mean over repeats, at the mean realized strength)
            if crit == 'b':
                mx = [float(np.mean(r['realized'])) for r in L]
                my = [cmean - float(np.mean(r['psnr'])) for r in L]
                ax.plot(mx, my, color=C['b'], lw=0.8, zorder=2, gid=gid(t='mean'))
            ys = [c['q' if crit == 'a' else 'dpsnr' if crit == 'b' else 'qd'] for c in cs]
            ys = [y for y in ys if math.isfinite(y)]
            ax.scatter([cx] * len(ys), ys, s=22, marker='D', facecolor='none', edgecolor=C['clean'], lw=0.8, zorder=3,
                       gid=gid(t='clean'))
            if crit == 'a':
                ax.axhline(T['q_min'], color=C['stable'], ls='--', lw=0.8, gid=gid(t='thr', name='q_min'))
                ax.set_ylim(-0.03, 1.03)
                ax.set_ylabel('(a) q')
            elif crit == 'b':
                ax.axhline(1.0, color=C['poor'], ls='--', lw=0.8, gid=gid(t='thr', name='1 dB'))
                ax.axhline(0.0, color='#DDDDDD', lw=0.6, zorder=0)
                pb = oc['psnr_b']
                if pb.get('case') == 'interpolated':
                    ax.scatter([pb['crossing']], [1.0], s=46, marker='x', color=C['poor'], lw=1.2, zorder=4,
                               gid=gid(t='crossing'))
                ax.set_ylim(*YB[kind])
                ax.set_ylabel('(b) ΔPSNR (dB)')
                if kind in AUX_KEY:                      # derived auxiliary axis: level means of d̄ / blur px
                    R6 = SC6.rep(scene, split)['levels'][(arm, kind, 'aligned')]
                    assert [float(x['level']) for x in R6] == [r['level'] for r in L]
                    ax_x = [float(np.mean(r['realized'])) for r in L]
                    ax_v = [SC6.aux_of(scene, split, arm, kind, x) for x in R6]
                    sec = ax.secondary_xaxis('top')
                    sec.set_xticks(ax_x)
                    sec.set_xticklabels(['%.3g' % v for v in ax_v], fontsize=6, rotation=40, ha='left')
                    sec.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
                    sec.set_xlabel('%s, px (derived)' % AUX_KEY[kind], fontsize=7, labelpad=2)
                    aux_rec[kind] = [{'x': x_, 'value': v_, 'label': '%.3g' % v_} for x_, v_ in zip(ax_x, ax_v)]
            else:
                ax.axhline(T['qd_min'], color=C['stable'], ls='--', lw=0.8, gid=gid(t='thr', name='qd_min'))
                ax.set_ylim(-0.03, 1.03)
                ax.set_ylabel('(c) qd')
            rec['%s/%s' % (kind, crit)] = [{'meta': m_, 'pts': p} for m_, p in readback(ax)]
        axs[i][0].annotate(kind, xy=(-0.30, 0.5), xycoords='axes fraction', rotation=90, va='center', ha='center',
                           fontsize=10, fontweight='bold')
    hd = ['(a) SSIM view retention q', '(b) PSNR loss ΔPSNR (top axis: derived px)', '(c) depth view retention qd']
    if 'blur' in kinds:
        fig.text(0.5, 0.12 / H_IN, 'blur: exposure time on a nominal 30 Hz time base (assumption, plan §4.3)', ha='center',
                 fontsize=8, style='italic')
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls='', marker=MK['stable'], mfc=C['stable'], mec='k', mew=0.3, label='repeat: stable'),
         Line2D([], [], ls='', marker=MK['degraded'], mfc=C['degraded'], mec='k', mew=0.3, label='repeat: degraded'),
         Line2D([], [], ls='', marker=MK['poor'], mfc=C['poor'], mec='k', mew=0.3, label='repeat: poor (a)'),
         Line2D([], [], ls='', marker='o', mfc=C['b'], mec='k', mew=0.3, label='repeat (b)'),
         Line2D([], [], ls='', marker='D', mfc='none', mec='k', label='clean ref, leave-one-out (4 refs)'),
         Line2D([], [], color=C['stable'], ls='--', label='q_min / qd_min (val calibration)'),
         Line2D([], [], color=C['poor'], ls='--', label='1 dB'),
         Line2D([], [], ls='', marker='x', color=C['poor'], label='1 dB crossing (interpolated)')]
    fig.legend(handles=h, loc='lower center', ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.6 / H_IN), borderaxespad=0)
    fig.tight_layout(rect=(0.02, 1.25 / H_IN, 1, 1 - 0.7 / H_IN), h_pad=2.6, w_pad=1.5)
    fig.text(0.005, 1 - 0.06 / H_IN, '%s · %s · arm %s · primary (aligned) score' % (
        F.SCENE_NAME[scene], 'validation' if split == 'val' else 'test', arm), ha='left', va='top', fontsize=9,
        fontweight='bold')
    for j in range(3):                                   # column headers in a reserved band above the top axes labels
        pos = axs[0][j].get_position()
        fig.text((pos.x0 + pos.x1) / 2, 1 - 0.36 / H_IN, hd[j], ha='center', va='top', fontsize=10)
    name = 'fig_curve_%s_%s_%s' % (scene, split, arm)
    NUM['curve'][name] = {'scene': scene, 'split': split, 'arm': arm, 'q_min': T['q_min'], 'qd_min': T['qd_min'],
                          'clean_psnr_mean': cmean, 'clean': cs, 'panels': rec, 'aux': aux_rec}
    save(fig, name)


# --------------------------------------------------------------------------------------------- fig_scores
def fig_scores(scene, split):
    keys = [('fixed', k) for k in F.KINDS] + [('so3', k) for k in F.GEOM]
    ncol = max(len(LV[(scene, split)][key]) for key in keys)
    fig, ax = plt.subplots(figsize=(1.25 * ncol + 2.2, 0.52 * len(keys) + 1.3))
    cells, marks = [], []
    for i, (arm, kind) in enumerate(keys):
        y = len(keys) - 1 - i
        L = LV[(scene, split)][(arm, kind)]
        oc = OC[(scene, split)][(arm, kind)]
        for j, r in enumerate(L):
            v = r['verdict'] if r['n'] > 0 else 'missing'
            face = C['poor'] if r['poor'] else C[v]
            p = Rectangle((j, y), 0.94, 0.86, facecolor=face, edgecolor='#444444', lw=0.4,
                          hatch='///' if r['poor'] else None,
                          gid=gid(t='cell', arm=arm, kind=kind, level=r['level'], verdict=v, poor=bool(r['poor'])))
            ax.add_patch(p)
            txt = '%g\nS%d D%d P%d' % (r['level'], r['nS'], r['nD'], r['nP'])
            ax.text(j + 0.47, y + 0.43, txt, ha='center', va='center', fontsize=6.8,
                    color='white' if r['poor'] else 'black', gid=gid(t='celltext', arm=arm, kind=kind, level=r['level']))
            for role, lv_ in (('l_S', oc['l_S']), ('l_D', oc['l_D']), ('l_P', oc['l_P'])):
                if lv_ is not None and abs(lv_ - r['level']) <= 1e-12 * max(1, lv_):
                    st = {'l_S': dict(ls='--', lw=1.4), 'l_D': dict(ls='-', lw=1.8), 'l_P': dict(ls=':', lw=1.8)}[role]
                    # s13 (audit A10-2): the l_P outline sits outside the l_D outline so that both stay visible
                    # when they mark the same level
                    o_ = 0.055 if role == 'l_P' else 0.02
                    ax.add_patch(Rectangle((j - o_, y - o_), 0.94 + 2 * o_, 0.86 + 2 * o_, fill=False, edgecolor='black', **st,
                                           gid=gid(t='mark', arm=arm, kind=kind, role=role, level=r['level'])))
        ax.text(-0.15, y + 0.43, '%s  %s (%s)' % (arm, kind, F.UNIT[kind]), ha='right', va='center', fontsize=8)
    ax.set_xlim(-0.15, ncol + 0.12)                      # room for the outline of the last column
    ax.set_ylim(-0.2, len(keys) + 0.05)
    ax.axis('off')
    for p in ax.patches:
        g = json.loads(p.get_gid()) if p.get_gid() else None
        if g and g['t'] == 'cell':
            cells.append(dict(g, face=matplotlib.colors.to_hex(p.get_facecolor())))
        elif g and g['t'] == 'mark':
            marks.append(dict(g, ls=p.get_linestyle()))
    texts = [dict(json.loads(t.get_gid()), text=t.get_text()) for t in ax.texts if t.get_gid()]
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    h = [Patch(facecolor=C['stable'], edgecolor='#444444', label='reproducibly stable'),
         Patch(facecolor=C['mixed'], edgecolor='#444444', label='mixed'),
         Patch(facecolor=C['degraded'], edgecolor='#444444', label='reproducibly degraded'),
         Patch(facecolor=C['poor'], edgecolor='#444444', hatch='///', label='degraded + reproducibly poor'),
         Line2D([], [], color='k', ls='--', lw=1.4, label=r'$\ell_S$ (onset interval start, open)'),
         Line2D([], [], color='k', ls='-', lw=1.8, label=r'$\ell_D$ (onset interval end)'),
         Line2D([], [], color='k', ls=':', lw=1.8, label=r'$\ell_P$ (collapse)')]
    ax.legend(handles=h, loc='upper center', bbox_to_anchor=(0.45, -0.0), ncol=4, frameon=False, fontsize=7.5)
    ax.text(0.0, len(keys) + 0.25, '%s · %s · (a) verdict per level, primary (aligned) score' % (
        F.SCENE_NAME[scene], 'validation' if split == 'val' else 'test'), ha='left', va='bottom', fontsize=8.5,
        fontweight='bold')
    ax.set_ylim(-0.2, len(keys) + 0.75)
    name = 'fig_scores_%s_%s' % (scene, split)
    NUM['scores'][name] = {'scene': scene, 'split': split, 'cells': cells, 'texts': texts, 'marks': marks}
    save(fig, name)


# --------------------------------------------------------------------------------------------- fig_trajectory
TRJ = [('ate_trans_cm', 'ATE translation (cm)'), ('ate_rot_deg', 'ATE rotation (°)'),
       ('rpe_trans_cm', 'RPE translation (cm)'), ('rpe_rot_deg', 'RPE rotation (°)')]
TY = {}
for kind in F.GEOM:
    for key, _ in TRJ:
        vals = []
        for s in F.SCENES:
            for r in F.trajectory(s, 'val'):
                if r['arm'] == 'so3' and r['kind'] in (kind, 'clean'):
                    vals += [float(r[key + '_before']), float(r[key + '_after'])]
        hi = max(vals)
        TY['%s/%s' % (kind, key)] = [FLOOR / 2.0, 10 ** math.ceil(math.log10(hi * 1.2))]
NUM['limits']['trajectory_y'] = TY


def realized_map(scene):
    """run_id -> realized strength, from the validation levels table (same runs as the trajectory table)"""
    m = {}
    for (arm, kind), L in LV[(scene, 'val')].items():
        for r in L:
            for k, x in zip(r['k_ok'], r['realized']):
                m[F.run_id(scene, kind, r['level'], k, arm)] = x
    return m


def fig_trajectory(scene):
    TR = [r for r in F.trajectory(scene, 'val') if r['arm'] == 'so3']
    rm = realized_map(scene)
    fig, axs = plt.subplots(len(F.GEOM), 4, figsize=(12, 2.4 * len(F.GEOM) + 0.6), squeeze=False)
    rec = {}
    for i, kind in enumerate(F.GEOM):
        cx = XL[kind]['clean_x']
        for j, (key, lab) in enumerate(TRJ):
            ax = axs[i][j]
            kind_xaxis(ax, kind)
            ax.set_yscale('log')
            ax.set_ylim(*TY['%s/%s' % (kind, key)])
            ax.axhline(FLOOR, color='#DDDDDD', lw=0.6, zorder=0)
            for r in TR:
                if r['kind'] not in (kind, 'clean'):
                    continue
                x = cx if r['kind'] == 'clean' else rm[r['run_id']]
                for ph, mk, fc in (('before', 'o', 'none'), ('after', 'o', C['after'])):
                    v = float(r['%s_%s' % (key, ph)])
                    y, floored = (v, False) if v >= FLOOR else (FLOOR, True)
                    ax.scatter([x], [y], s=15, marker='v' if floored else mk,
                               facecolor=fc, edgecolor=C['before'] if ph == 'before' else 'k', lw=0.6 if ph == 'before' else 0.3,
                               zorder=3 if ph == 'after' else 2,
                               gid=gid(t=ph, run=r['run_id'], value=v, floored=floored))
            ax.set_ylabel(lab)
            rec['%s/%s' % (kind, key)] = [{'meta': m_, 'pts': p} for m_, p in readback(ax)]
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls='', marker='o', mfc='none', mec=C['before'], label='input poses (before optimisation)'),
         Line2D([], [], ls='', marker='o', mfc=C['after'], mec='k', mew=0.3, label='SO3xR3-optimised poses (after)'),
         Line2D([], [], ls='', marker='v', mfc='none', mec=C['before'], label='value < 1e-4, drawn at 1e-4')]
    fig.legend(handles=h, loc='lower center', ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.005))
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.text(0.005, 0.995, '%s · so3 runs: input poses vs SO3xR3-optimised poses (trajectory table of the evaluation; '
             'same for validation and test)' % F.SCENE_NAME[scene], ha='left', va='top', fontsize=9, fontweight='bold')
    name = 'fig_trajectory_%s' % scene
    NUM['trajectory'][name] = {'scene': scene, 'floor': FLOOR, 'panels': rec}
    save(fig, name)


# --------------------------------------------------------------------------------------------- fig_vs_tum
SCOL = {'room0': '#0072B2', 'office0': '#009E73', 'fr3': '#E69F00', 'fr1': '#CC79A7'}
VMK = {'stable': dict(marker='o', fill=True), 'mixed': dict(marker='o', fill=False), 'degraded': dict(marker='s', fill=True)}


def vs_rows(scene, split, arm, kind):
    """level rows (aligned) of the remote report table of a Replica or v2 scene (s06_common readers, sha256 recorded)"""
    return SC6.rep(scene, split)['levels'][(arm, kind, 'aligned')]


def fig_vs_tum(arm, split):
    kinds = F.ARM_KINDS[arm]
    fig, axs = plt.subplots(len(kinds), 2, figsize=(11, 2.5 * len(kinds) + 1.1), squeeze=False,
                            gridspec_kw={'width_ratios': [1.35, 1]})
    rec = {}
    SC6.CUR.clear()
    for i, kind in enumerate(kinds):
        for j, group in enumerate((('room0', 'office0', 'fr3'), ('fr1',))):
            ax = axs[i][j]
            ax.set_xscale('log')
            ax.set_yscale('symlog', linthresh=0.1, linscale=1.0)
            ax.yaxis.set_major_locator(matplotlib.ticker.FixedLocator([-0.1, 0, 0.1, 1, 10]))
            ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: '%g' % v))
            ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
            ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(base=10, numticks=12))
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: '%g' % v))
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            ax.axhline(1.0, color=C['poor'], ls='--', lw=0.8, gid=gid(t='thr', name='1 dB'))
            ax.axhline(0.0, color='#DDDDDD', lw=0.6, zorder=0)
            for sc in group:
                R = vs_rows(sc, split, arm, kind)
                xs = [float(np.mean(json.loads(r['realized']))) for r in R]
                ys = [float(r['delta_psnr']) for r in R]
                ax.plot(xs, ys, color=SCOL[sc], lw=1.0, zorder=2, gid=gid(t='line', scene=sc))
                for x, y, r in zip(xs, ys, R):
                    v = r['verdict']
                    st = VMK[v]
                    ax.scatter([x], [y], s=26, marker=st['marker'], facecolor=SCOL[sc] if st['fill'] else 'white',
                               edgecolor=SCOL[sc], lw=1.0, zorder=3,
                               gid=gid(t='pt', scene=sc, level=float(r['level']), verdict=v, n=int(r['n']),
                                       nS=int(r['nS']), nD=int(r['nD'])))
            lo_, hi_ = ax.get_xlim()
            if hi_ / lo_ < 100:                          # narrow range (blur): label 1, 2, 5 per decade
                ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(base=10, subs=(1, 2, 5), numticks=12))
            ax.set_xlabel('realized %s (%s), level mean' % (kind, F.UNIT[kind]))
            ax.set_ylabel('ΔPSNR (dB), symlog\n(linear within ±0.1)', fontsize=8)
            if j == 0:                               # s08 (audit A10-4): name fr3 levels that Replica does not have
                lv_r = {float(r['level']) for r in vs_rows('room0', split, arm, kind)}
                extra = sorted(float(r['level']) for r in vs_rows('fr3', split, arm, kind) if float(r['level']) not in lv_r)
            ax.set_title(('Replica room0, office0 and TUM fr3 (same levels%s)' % (
                '; fr3 also v2 densify level%s %s' % ('s' if len(extra) > 1 else '', ', '.join('%g' % x for x in extra))
                if extra else '')) if j == 0 else 'TUM fr1 (own levels)',
                         fontsize=8.5)
            rec['%s/%s' % (kind, 'same' if j == 0 else 'fr1')] = [{'meta': m_, 'pts': p_} for m_, p_ in readback(ax)]
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=SCOL[s_], lw=1.0, label=lab) for s_, lab in
         (('room0', 'Replica room0'), ('office0', 'Replica office0'), ('fr3', 'TUM fr3 (WP2 v2)'), ('fr1', 'TUM fr1 (WP2 v2)'))]
    h += [Line2D([], [], ls='', marker='o', mfc='#777777', mec='#777777', label='(a) stable'),
          Line2D([], [], ls='', marker='o', mfc='white', mec='#777777', label='(a) mixed'),
          Line2D([], [], ls='', marker='s', mfc='#777777', mec='#777777', label='(a) degraded'),
          Line2D([], [], color=C['poor'], ls='--', label='1 dB')]
    fig.legend(handles=h, loc='lower center', ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.05 if len(kinds) > 2 else 0.1))
    v2 = sorted(p for p in SC6.CUR if 'wp2-v2-degradations' in p)
    src = 'WP2 v2 sources (sha256): ' + '; '.join('%s %s' % (SC6._mirror_rel(p), SC6.READ[p][:12]) for p in v2)
    import textwrap
    note = ('arm %s · %s. ΔPSNR = clean mean − level mean of the same arm and split (aligned score); v2 rows may hold '
            '> 2 repeats (densify round).' % (arm, 'validation' if split == 'val' else 'test')) + (' blur: nominal 30 Hz time base (assumption).' if 'blur' in kinds else '')
    fig.text(0.01, 0.002, '\n'.join(textwrap.wrap(note, 170) + textwrap.wrap(src, 170)), fontsize=6.3, va='bottom')
    fig.tight_layout(rect=(0, 0.115 if len(kinds) > 2 else 0.22, 1, 1), h_pad=1.4)
    name = 'fig_vs_tum_%s_%s' % (arm, split)
    NUM['vs_tum'][name] = {'arm': arm, 'split': split, 'panels': rec, 'v2_sources': {p: SC6.READ[p] for p in v2},
                           'source_note': src}
    save(fig, name)


# --------------------------------------------------------------------------------------------- fig_renders (PIL grid)
_MANP = os.path.join(F.CACHE, 'fetch_manifest.json')  # pub-vamr: renders are not in the repo; skip them if absent
MAN = json.load(open(_MANP)) if os.path.exists(_MANP) else None
ERR_MAX, GT_MAX = 0.5, 5.0
CM_ERR = (np.asarray(matplotlib.colormaps['magma'](np.linspace(0, 1, 256)))[:, :3] * 255).round().astype(np.uint8)
CM_GT = (np.asarray(matplotlib.colormaps['viridis'](np.linspace(0, 1, 256)))[:, :3] * 255).round().astype(np.uint8)
INVALID = np.array([200, 200, 200], np.uint8)
FONT = ImageFont.truetype(os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data', 'fonts', 'ttf', 'DejaVuSans.ttf'), 15)
FONTB = ImageFont.truetype(os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data', 'fonts', 'ttf', 'DejaVuSans-Bold.ttf'), 15)


def cached(host, rel):
    k = '%s/%s' % (host, rel)
    if k not in MAN['files']:
        raise SystemExit('not fetched: ' + k)
    p = os.path.join(F.CACHE, host, rel)
    if F.sha256(p) != MAN['files'][k]['sha256']:
        raise SystemExit('cache sha256 changed: ' + k)
    return p, MAN['files'][k]


def colorize(a, lut, vmax, valid):
    idx = np.clip(np.floor(a / vmax * 255.0 + 0.5), 0, 255).astype(np.int64)
    out = lut[idx]
    out[~valid] = INVALID
    return out


def depth_err_rgb(pred, gt, acc):
    """|pred - GT| (m) on supported pixels (GT finite > 0, pred finite, accumulation ≥ 0.5: plan §3.3), 0-0.5 m magma
    (values above saturate); unsupported/no reference = grey"""
    valid = np.isfinite(gt) & (gt > 0) & np.isfinite(pred) & np.isfinite(acc) & (acc >= 0.5)
    err = np.where(valid, np.abs(pred - gt), 0.0)
    return colorize(err, CM_ERR, ERR_MAX, valid), err, valid


def half(img):
    h, w = img.shape[:2]
    return np.asarray(Image.fromarray(img).resize((w // 2, h // 2), Image.Resampling.BOX))


def fig_renders_grid(scene, arm, kind):
    sel = F.render_selection(scene, arm, kind)
    sv = SV[(scene, 'val')]['runs']
    vj = F.views_json(scene)['views']['val']
    fr = {f['rgb']: f for f in F.split_json(scene)['frames']}
    tiles = []                                      # (row, col, array, source info)
    for vi, v in enumerate(F.VIEWS):
        f = fr[vj[v]['rgb']]
        prgb, irgb = cached('va', 'data/%s/frames/%s' % (F.SCENE_DIR[scene], f['rgb']))
        pdep, idep = cached('va', 'data/%s/frames/%s' % (F.SCENE_DIR[scene], f['depth']))
        gt_rgb = np.asarray(Image.open(prgb).convert('RGB'))
        gt_d = np.asarray(Image.open(pdep)).astype(np.float64) / 5000.0
        tiles.append((2 * vi, 0, gt_rgb, {'kind': 'gt_rgb', 'src': [irgb['remote_path']], 'sha256': [irgb['sha256']]}))
        tiles.append((2 * vi + 1, 0, colorize(gt_d, CM_GT, GT_MAX, gt_d > 0),
                      {'kind': 'gt_depth', 'src': [idep['remote_path']], 'sha256': [idep['sha256']]}))
        for ci, (role, lv, k, rid) in enumerate(sel):
            att, host = int(sv[rid]['attempt']), sv[rid]['host']
            base = 'outputs/%s/runs/%s/a%d/eval/views/val_%s_' % (scene, rid, att, v)
            pr, ir = cached(host, base + 'rgb.png')
            pd, idd = cached(host, base + 'depth_m.npy')
            pa, ia = cached(host, base + 'acc.npy')
            rgb = np.asarray(Image.open(pr).convert('RGB'))
            pred = np.load(pd).astype(np.float64)
            acc = np.load(pa).astype(np.float64)
            erg, err, valid = depth_err_rgb(pred, gt_d, acc)
            tiles.append((2 * vi, ci + 1, rgb, {'kind': 'render_rgb', 'run': rid, 'attempt': att, 'host': host,
                                                'src': [ir['remote_path']], 'sha256': [ir['sha256']]}))
            tiles.append((2 * vi + 1, ci + 1, erg, {
                'kind': 'depth_err', 'run': rid, 'attempt': att, 'host': host,
                'src': [idd['remote_path'], ia['remote_path'], idep['remote_path']],
                'sha256': [idd['sha256'], ia['sha256'], idep['sha256']],
                'median_err_m': float(np.median(err[valid])) if valid.any() else None,
                'valid_frac': float(valid.mean())}))
    th, tw = tiles[0][2].shape[0] // 2, tiles[0][2].shape[1] // 2
    ncol, nrow = len(sel) + 1, 6
    LM, TM, G, BM = 150, 96, 4, 70
    W, Hh = LM + ncol * (tw + G), TM + nrow * (th + G) + BM
    canvas = Image.new('RGB', (W, Hh), 'white')
    dr = ImageDraw.Draw(canvas)
    boxes = []
    for (r, c, arr, info) in tiles:
        x0, y0 = LM + c * (tw + G), TM + r * (th + G)
        t = half(arr)
        canvas.paste(Image.fromarray(t), (x0, y0))
        boxes.append(dict(info, row=r, col=c, box=[x0, y0, x0 + t.shape[1], y0 + t.shape[0]]))
    heads = [('GT', '')] + [(role, ('clean, k0' if lv is None else 'ℓ = %g %s, k%d' % (lv, F.UNIT[kind], k)))
                            for role, lv, k, rid in sel]
    dr.text((8, 6), '%s · validation · %s · %s (%s): representative views V-near / V-mid / V-far' % (
        F.SCENE_NAME[scene], arm, kind, F.UNIT[kind]), fill='black', font=FONTB)
    for c, (a, b) in enumerate(heads):
        x0 = LM + c * (tw + G)
        dr.text((x0 + 4, 38), a, fill='black', font=FONTB)
        dr.text((x0 + 4, 62), b, fill='black', font=FONT)
    for vi, v in enumerate(F.VIEWS):
        for j in range(2):
            y0 = TM + (2 * vi + j) * (th + G)
            # (unchanged layout; Replica tiles are 600×340 after the 2× BOX downscale)
            dr.text((8, y0 + th // 2 - 18), v, fill='black', font=FONTB)
            dr.text((8, y0 + th // 2 + 2), 'RGB' if j == 0 else 'GT depth /\n|depth err|', fill='black', font=FONT)
    # colour bars
    yb = TM + nrow * (th + G) + 10
    for x0, lut, vmax, lab in ((LM, CM_GT, GT_MAX, 'GT depth 0–%g m (viridis; above saturates)' % GT_MAX),
                               (LM + 2 * (tw + G), CM_ERR, ERR_MAX, '|depth error| 0–%g m (magma; above saturates)' % ERR_MAX)):
        bar = np.repeat(lut[np.newaxis, :, :], 14, axis=0)
        bar = np.asarray(Image.fromarray(bar).resize((2 * tw - 20, 14), Image.Resampling.NEAREST))
        canvas.paste(Image.fromarray(bar), (x0, yb))
        dr.text((x0, yb + 18), '0', fill='black', font=FONT)
        dr.text((x0 + 2 * tw - 50, yb + 18), '%g m' % vmax, fill='black', font=FONT)
        dr.text((x0 + 60, yb + 18), lab, fill='black', font=FONT)
    dr.text((LM + 4 * (tw + G) if ncol > 4 else LM, yb + 38), 'grey = no GT depth or accumulation < 0.5', fill='black', font=FONT)
    if kind == 'blur':
        dr.text((LM, yb + 38), 'blur: exposure time on a nominal 30 Hz time base (assumption, plan §4.3)', fill='black',
                font=FONT)
    name = 'fig_renders_%s_val_%s_%s' % (scene, arm, kind)
    p = os.path.join(F.FIGDIR, name + '.png')
    canvas.save(p, optimize=False, compress_level=6)
    NUM['files'][name + '.png'] = F.sha256(p)
    NUM['renders'][name] = {'scene': scene, 'arm': arm, 'kind': kind, 'split': 'val',
                            'columns': [{'role': role, 'level': lv, 'k': k, 'run': rid} for role, lv, k, rid in sel],
                            'tile_wh': [tw, th], 'resize': 'PIL BOX to (w//2, h//2)', 'err_max_m': ERR_MAX,
                            'gt_max_m': GT_MAX, 'tiles': boxes}
    print('wrote', p)


def main():
    for s in F.SCENES:
        for sp in ('val', 'test'):
            for arm in F.ARM_KINDS:
                fig_curve(s, sp, arm)
            fig_scores(s, sp)
        fig_trajectory(s)
    for arm in F.ARM_KINDS:
        for sp in ('val', 'test'):
            fig_vs_tum(arm, sp)
    for s in F.SCENES:
        for arm, kinds in F.ARM_KINDS.items():
            for kind in kinds:
                if MAN is not None:
                    fig_renders_grid(s, arm, kind)
    NUM['inputs_sha256'] = dict(sorted(F.READ.items()))
    NUM['fetch_manifest_sha256'] = F.sha256(_MANP) if MAN is not None else None
    NUM['script_sha256'] = {x: F.sha256(os.path.join(os.path.dirname(os.path.abspath(__file__)), x))
                            for x in ('s07_figures.py', 's07_figlib.py', 's06_common.py')}
    NUM['versions'] = {'matplotlib': matplotlib.__version__, 'numpy': np.__version__,
                       'pillow': Image.__version__ if hasattr(Image, '__version__') else __import__('PIL').__version__}
    with open(os.path.join(F.FIGDIR, 'data', 'figure_numbers.json'), 'w') as f:
        json.dump(NUM, f, indent=1, sort_keys=True, default=float)
    print('figures', len(NUM['files']))


if __name__ == '__main__':
    main()
