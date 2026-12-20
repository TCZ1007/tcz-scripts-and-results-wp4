"""wp2-replica s15a: figures of Section 11 "Fine round (plan revision V2)" (PNG) + figures/data/figure_numbers_fine.json.
Same drawing conventions as s07_figures.py (fig_curve, fig_scores); the merged-grid tables are the input.

  ../wp2-v2-degradations/.venv-fig/bin/python -B scripts/s15_fine_figures.py      (read-only use of that venv, as s07)

Inputs: only the merged-grid report tables outputs/<scene>/report_val_v2/ (levels.csv, onset_collapse.csv, per_view.csv,
scores_val.json; written by the reviewed s13_50_report_v2.py) and data/<scene>/levels_v2.json of the va mirror. Nothing
is re-scored. Figures (figures/), validation only, `fixed` arm, primary (aligned) score:
  fig_fine_curve_<scene>_val.png   rows = kinds, columns = (a) q, (b) ΔPSNR, (c) qd; one marker per repeat at its realized
                                   strength; repeats at the new (V2) levels drawn larger with a heavy black edge
  fig_fine_scores_<scene>_val.png  (a) verdict per merged-grid level; new-level cells with a black corner mark and "V2"; onset
                                   interval (ℓ_S, ℓ_D] and collapse ℓ_P outlines of the merged grid
figure_numbers_fine.json: every plotted value read back from the drawn artists; checked by scripts/figure_asserts_fine.py.
Written in s15a (2026-12-07).
"""
import json
import math
import os
import sys
sys.dont_write_bytecode = True

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s07_figlib as F  # noqa: E402

DPI = 200
matplotlib.rcParams.update({
    'font.size': 9, 'font.family': 'serif', 'font.serif': ['DejaVu Serif'], 'axes.labelsize': 9, 'xtick.labelsize': 8,
    'ytick.labelsize': 8, 'legend.fontsize': 8, 'savefig.dpi': DPI, 'axes.spines.top': False,
    'axes.spines.right': False, 'mathtext.fontset': 'dejavuserif', 'svg.hashsalt': 's15a', 'path.simplify': False})
C = {'stable': '#0072B2', 'degraded': '#E69F00', 'poor': '#D55E00', 'mixed': '#BBBBBB', 'missing': '#FFFFFF',
     'clean': '#000000', 'b': '#555555'}
MK = {'stable': 'o', 'degraded': 's', 'poor': 'v'}
SIZE = {False: 14, True: 34}                       # coarse repeat / new-level repeat
EDGE = {False: 0.3, True: 1.1}
NUM = {'files': {}, 'curve': {}, 'scores': {}, 'limits': {}}
os.makedirs(os.path.join(F.FIGDIR, 'data'), exist_ok=True)
SPLIT = 'val'
ARM = 'fixed'


def rdir(scene):
    return os.path.join(F.OUT, scene, 'report_val_v2')


def save(fig, name):
    p = os.path.join(F.FIGDIR, name + '.png')
    fig.savefig(p, dpi=DPI, bbox_inches='tight', pad_inches=0.05, metadata={'Software': None})
    plt.close(fig)
    NUM['files'][name + '.png'] = F.sha256(p)
    print('wrote', p)


def gid(**kw):
    return json.dumps(kw, sort_keys=True)


def readback(ax):
    out = []
    for a in list(ax.collections) + list(ax.lines):
        g = a.get_gid()
        if not g:
            continue
        if hasattr(a, 'get_offsets') and not hasattr(a, 'get_xdata'):
            pts = np.asarray(a.get_offsets(), dtype=float).tolist()
        else:
            pts = [[float(x), float(y)] for x, y in zip(a.get_xdata(), a.get_ydata())]
        m = json.loads(g)
        if m.get('t') == 'rep':
            m['size'] = float(a.get_sizes()[0])
            m['edge_lw'] = float(np.asarray(a.get_linewidths(), dtype=float)[0])
        out.append((m, pts))
    out.append(({'t': 'lims', 'xscale': ax.get_xscale(), 'yscale': ax.get_yscale()},
                [list(map(float, ax.get_xlim())), list(map(float, ax.get_ylim()))]))
    return out


# --------------------------------------------------------------------------------------------- data (merged grid, val)
def levels(scene):
    out = {}
    for r in F.rows(os.path.join(rdir(scene), 'levels.csv')):
        if r['score_type'] != F.PRIMARY or r['arm'] != ARM:
            continue
        d = dict(r)
        for k in ('k_ok', 'realized', 'q', 'classes', 'poor_flags', 'psnr', 'qd', 'depth_classes'):
            d[k] = json.loads(r[k])
        for k in ('coarse', 'poor'):
            if r[k] not in ('True', 'False'):
                raise ValueError('bad bool %s=%r' % (k, r[k]))
            d[k] = r[k] == 'True'
        for k in ('level', 'delta_psnr'):
            d[k] = float(r[k])
        for k in ('n', 'nS', 'nD', 'nP'):
            d[k] = int(r[k])
        out.setdefault(r['kind'], []).append(d)
    for v in out.values():
        v.sort(key=lambda x: x['level'])
    return out


def onset(scene):
    out = {}
    for r in F.rows(os.path.join(rdir(scene), 'onset_collapse.csv')):
        if r['score_type'] != F.PRIMARY or r['arm'] != ARM:
            continue
        d = dict(r)
        d['psnr_b'] = json.loads(r['psnr_b'])
        for k in ('l_S', 'l_D', 'l_P'):
            d[k] = float(r[k]) if r[k] != '' else None
        out[r['kind']] = d
    return out


def per_view(scene):
    out = {}
    for r in F.rows(os.path.join(rdir(scene), 'per_view.csv')):
        if r['score_type'] != F.PRIMARY:
            continue
        out.setdefault(r['run_id'], {})[r['view']] = {k: float(r[k]) for k in ('ssim', 'psnr', 'lpips', 'mae', 'cov')}
    return out


LV = {s: levels(s) for s in F.SCENES}
OC = {s: onset(s) for s in F.SCENES}
PV = {s: per_view(s) for s in F.SCENES}
SV = {s: F.jload(os.path.join(rdir(s), 'scores_val.json')) for s in F.SCENES}
NEW = {s: F.jload(os.path.join(F.MIR, 'data', F.SCENE_DIR[s], 'levels_v2.json')) for s in F.SCENES}


def clean_stats(scene):
    """per clean ref c (fixed arm): q_LOO, ΔPSNR_LOO, qd_LOO vs the other 4 refs; mean clean PSNR (as s07_figures)"""
    pv = PV[scene]
    ids = [F.run_id(scene, 'clean', None, k, ARM) for k in range(5)]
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


XL, YB = {}, {}
for kind in F.KINDS:
    xs, ys = [], []
    for s in F.SCENES:
        cs, cm = clean_stats(s)
        for r in LV[s][kind]:
            xs += r['realized']
            ys += [cm - p for p in r['psnr']] + [x['dpsnr'] for x in cs]
    lo, hi = min(xs), max(xs)
    XL[kind] = {'xlim': [lo / 30.0, hi * 2.0], 'clean_x': lo / 12.0, 'sep_x': lo / 3.5, 'tick_min': lo / 1.8}
    YB[kind] = [min(-0.5, min(ys) - 0.3), max(1.5, max(ys) * 1.08 + 0.3)]
NUM['limits'] = {'x': XL, 'b_y': YB}


def kind_xaxis(ax, kind):
    x = XL[kind]
    ax.set_xscale('log')
    ax.set_xlim(*x['xlim'])
    ax.axvline(x['sep_x'], color='#DDDDDD', lw=0.8, zorder=0)
    ticks = [t for t in ax.get_xticks() if x['tick_min'] <= t <= x['xlim'][1]]
    ax.set_xticks([x['clean_x']] + ticks)
    ax.set_xticklabels(['clean'] + ['%g' % t for t in ticks])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel('realized %s (%s)' % (kind, F.UNIT[kind]))


# --------------------------------------------------------------------------------------------- fig_fine_curve
def fig_curve(scene):
    kinds = F.KINDS
    H_IN = 2.55 * len(kinds) + 1.5
    fig, axs = plt.subplots(len(kinds), 3, figsize=(11, H_IN), squeeze=False)
    T = SV[scene]['thresholds_used']['%s/%s' % (ARM, F.PRIMARY)]
    cs, cmean = clean_stats(scene)
    rec = {}
    for i, kind in enumerate(kinds):
        L = LV[scene][kind]
        oc = OC[scene][kind]
        cx = XL[kind]['clean_x']
        for j, crit in enumerate(('a', 'b', 'c')):
            ax = axs[i][j]
            kind_xaxis(ax, kind)
            for r in L:
                fine = not r['coarse']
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
                    ax.scatter([x], [y], s=SIZE[fine], marker=m, facecolor=col, edgecolor='k', lw=EDGE[fine],
                               zorder=4 if fine else 3, gid=gid(t='rep', level=r['level'], k=k, cls=cls, fine=fine))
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
                    ax.scatter([pb['crossing']], [1.0], s=46, marker='x', color=C['poor'], lw=1.2, zorder=5,
                               gid=gid(t='crossing'))
                ax.set_ylim(*YB[kind])
                ax.set_ylabel('(b) ΔPSNR (dB)')
            else:
                ax.axhline(T['qd_min'], color=C['stable'], ls='--', lw=0.8, gid=gid(t='thr', name='qd_min'))
                ax.set_ylim(-0.03, 1.03)
                ax.set_ylabel('(c) qd')
            rec['%s/%s' % (kind, crit)] = [{'meta': m_, 'pts': p} for m_, p in readback(ax)]
        axs[i][0].annotate(kind, xy=(-0.30, 0.5), xycoords='axes fraction', rotation=90, va='center', ha='center',
                           fontsize=10, fontweight='bold')
    hd = ['(a) SSIM view retention q', '(b) PSNR loss ΔPSNR', '(c) depth view retention qd']
    fig.text(0.5, 0.12 / H_IN, 'blur: exposure time on a nominal 30 Hz time base (assumption, plan §4.3)', ha='center',
             fontsize=8, style='italic')
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls='', marker=MK['stable'], mfc=C['stable'], mec='k', mew=0.3, label='repeat: stable'),
         Line2D([], [], ls='', marker=MK['degraded'], mfc=C['degraded'], mec='k', mew=0.3, label='repeat: degraded'),
         Line2D([], [], ls='', marker=MK['poor'], mfc=C['poor'], mec='k', mew=0.3, label='repeat: poor (a)'),
         Line2D([], [], ls='', marker='o', mfc='#FFFFFF', mec='k', mew=1.1, ms=7, label='new level (V2): large, heavy edge'),
         Line2D([], [], ls='', marker='o', mfc=C['b'], mec='k', mew=0.3, label='repeat (b)'),
         Line2D([], [], ls='', marker='D', mfc='none', mec='k', label='clean ref, leave-one-out (4 refs)'),
         Line2D([], [], color=C['stable'], ls='--', label='q_min / qd_min (val calibration)'),
         Line2D([], [], color=C['poor'], ls='--', label='1 dB'),
         Line2D([], [], ls='', marker='x', color=C['poor'], label='1 dB crossing (interpolated, merged grid)')]
    fig.legend(handles=h, loc='lower center', ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.45 / H_IN), borderaxespad=0)
    fig.tight_layout(rect=(0.02, 1.35 / H_IN, 1, 1 - 0.7 / H_IN), h_pad=2.6, w_pad=1.5)
    fig.text(0.005, 1 - 0.06 / H_IN, '%s · validation · arm fixed · merged grid (coarse + V2 levels) · primary (aligned) '
             'score' % F.SCENE_NAME[scene], ha='left', va='top', fontsize=9, fontweight='bold')
    for j in range(3):
        pos = axs[0][j].get_position()
        fig.text((pos.x0 + pos.x1) / 2, 1 - 0.36 / H_IN, hd[j], ha='center', va='top', fontsize=10)
    name = 'fig_fine_curve_%s_val' % scene
    NUM['curve'][name] = {'scene': scene, 'split': SPLIT, 'arm': ARM, 'q_min': T['q_min'], 'qd_min': T['qd_min'],
                          'clean_psnr_mean': cmean, 'clean': cs, 'panels': rec}
    save(fig, name)


# --------------------------------------------------------------------------------------------- fig_fine_scores
def fig_scores(scene):
    keys = list(F.KINDS)
    ncol = max(len(LV[scene][k]) for k in keys)
    fig, ax = plt.subplots(figsize=(1.05 * ncol + 2.2, 0.62 * len(keys) + 1.3))
    cells, marks = [], []
    for i, kind in enumerate(keys):
        y = len(keys) - 1 - i
        L = LV[scene][kind]
        oc = OC[scene][kind]
        for j, r in enumerate(L):
            v = r['verdict'] if r['n'] > 0 else 'missing'
            fine = not r['coarse']
            face = C['poor'] if r['poor'] else C[v]
            p = Rectangle((j, y), 0.94, 0.86, facecolor=face, edgecolor='#444444', lw=0.4,
                          hatch='///' if r['poor'] else None,
                          gid=gid(t='cell', kind=kind, level=r['level'], verdict=v, poor=bool(r['poor']), fine=fine))
            ax.add_patch(p)
            if fine:                                     # new (V2) level: black corner triangle (outlines stay free)
                ax.add_patch(Polygon([(j, y + 0.86), (j + 0.22, y + 0.86), (j, y + 0.86 - 0.30)], closed=True,
                                     facecolor='black', edgecolor='white', lw=0.5, zorder=3,
                                     gid=gid(t='v2mark', kind=kind, level=r['level'])))
            txt = '%s%g\nS%d D%d P%d' % ('V2 ' if fine else '', r['level'], r['nS'], r['nD'], r['nP'])
            ax.text(j + 0.47, y + 0.43, txt, ha='center', va='center', fontsize=6.3,
                    color='white' if r['poor'] else 'black', gid=gid(t='celltext', kind=kind, level=r['level']))
            for role, lv_ in (('l_S', oc['l_S']), ('l_D', oc['l_D']), ('l_P', oc['l_P'])):
                if lv_ is not None and abs(lv_ - r['level']) <= 1e-12 * max(1, lv_):
                    st = {'l_S': dict(ls='--', lw=1.4), 'l_D': dict(ls='-', lw=1.8), 'l_P': dict(ls=':', lw=1.8)}[role]
                    o_ = 0.075 if role == 'l_P' else 0.035
                    ax.add_patch(Rectangle((j - o_, y - o_), 0.94 + 2 * o_, 0.86 + 2 * o_, fill=False, edgecolor='black',
                                           **st, gid=gid(t='mark', kind=kind, role=role, level=r['level'])))
        ax.text(-0.15, y + 0.43, 'fixed  %s (%s)' % (kind, F.UNIT[kind]), ha='right', va='center', fontsize=8)
    ax.set_xlim(-0.15, ncol + 0.12)
    ax.axis('off')
    for p in ax.patches:
        g = json.loads(p.get_gid()) if p.get_gid() else None
        if g and g['t'] == 'cell':
            cells.append(dict(g, face=matplotlib.colors.to_hex(p.get_facecolor())))
        elif g and g['t'] == 'v2mark':
            marks.append(dict(g))
        elif g and g['t'] == 'mark':
            marks.append(dict(g, ls=p.get_linestyle()))
    texts = [dict(json.loads(t.get_gid()), text=t.get_text()) for t in ax.texts if t.get_gid()]
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    h = [Patch(facecolor=C['stable'], edgecolor='#444444', label='reproducibly stable'),
         Patch(facecolor=C['mixed'], edgecolor='#444444', label='mixed'),
         Patch(facecolor=C['degraded'], edgecolor='#444444', label='reproducibly degraded'),
         Patch(facecolor=C['poor'], edgecolor='#444444', hatch='///', label='degraded + reproducibly poor'),
         Line2D([], [], ls='', marker=(3, 0, 90), ms=8, mfc='black', mec='black', label='new level (V2): corner mark + "V2"'),
         Line2D([], [], color='k', ls='--', lw=1.4, label=r'$\ell_S$ (onset interval start, open)'),
         Line2D([], [], color='k', ls='-', lw=1.8, label=r'$\ell_D$ (onset interval end)'),
         Line2D([], [], color='k', ls=':', lw=1.8, label=r'$\ell_P$ (collapse, merged-grid adjacency)')]
    ax.legend(handles=h, loc='upper center', bbox_to_anchor=(0.45, -0.0), ncol=4, frameon=False, fontsize=7.5)
    ax.text(0.0, len(keys) + 0.25, '%s · validation · fixed arm · (a) verdict per merged-grid level, primary (aligned) score'
            ' · blur on a nominal 30 Hz time base (assumption)' % F.SCENE_NAME[scene], ha='left', va='bottom', fontsize=8.5,
            fontweight='bold')
    ax.set_ylim(-0.2, len(keys) + 0.75)
    name = 'fig_fine_scores_%s_val' % scene
    NUM['scores'][name] = {'scene': scene, 'split': SPLIT, 'cells': cells, 'texts': texts, 'marks': marks}
    save(fig, name)


def main():
    for s in F.SCENES:
        fig_curve(s)
        fig_scores(s)
    NUM['inputs_sha256'] = dict(sorted(F.READ.items()))
    p = os.path.join(F.FIGDIR, 'data', 'figure_numbers_fine.json')
    with open(p, 'w') as f:
        json.dump(NUM, f, indent=1, sort_keys=True)
    print('wrote', p)


if __name__ == '__main__':
    main()
