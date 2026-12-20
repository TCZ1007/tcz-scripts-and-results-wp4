"""wp2-replica s15a: independent rescoring of the merged grid (coarse + plan revision V2 levels) for results_check.py R11
and figure_asserts_fine.py (stdlib only, local, read-only).

Independent of the remote scorer (v2_score / s04_60_report) and of s15_fine_tables.py: it reuses the s06 independent
primitives (s06_results_lib: exact-fraction q, votes, onset/collapse in the plan's wording, (b) interpolation) and reads
the per-view metrics of outputs/<scene>/report_<split>_v2/per_view.csv and the run records of the mirror.
q_low is the coarse value: L.score('val') recomputes it from the coarse validation run set (= val_frozen.json, checked
by R5) and it is never recomputed from the merged set (plan revision V2 §5). Thresholds = locked val calibration; test
q_min = val clean leave-one-out minimum (plan §6.8). Written in s15a (2026-12-07). Never reads sealed/.
"""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s06_results_lib as L  # noqa: E402

V2DIR = {'val': 'report_val_v2', 'test': 'report_test_v2'}


def vdir(scene, split):
    return os.path.join(L.OUT, scene, V2DIR[split])


def vper_view(scene, split):
    out = {}
    for r in L.csv_rows(os.path.join(vdir(scene, split), 'per_view.csv')):
        key = (r['run_id'], int(r['attempt']))
        m = {k: float(r[k]) if r[k] not in ('', 'None', 'nan') else float('nan')
             for k in ('ssim', 'psnr', 'lpips', 'mae', 'rmse', 'absrel', 'cov')}
        out.setdefault(key, {}).setdefault(r['score_type'], {})[r['view']] = m
    return out


def coarse_q_low():
    if not L.Q_LOW:
        L.score('val')
    return dict(L.Q_LOW)


def planned(scene):
    ids = []
    for st in ('s05', 's14'):
        ids += [r['run_id'] for r in L.jload(os.path.join(L.OUT, 'queue', 'runlist_%s.json' % st))['runs']]
    return sorted(r for r in ids if r.startswith(scene + '_'))


def score_merged(split):
    """same structure as s06_results_lib.score (runs, cells, clean, q_low) for the merged-grid run sets"""
    qlow = coarse_q_low()
    cal = L.calibration()
    excl = L.excluded()
    out = {'runs': {}, 'cells': {}, 'clean': {}, 'q_low': qlow, 'final': {}}
    for scene in L.SCENES:
        views = L.split_views(scene, split)
        pv = vper_view(scene, split)
        fa = {r: L.final_attempt(r, excl) for r in planned(scene)}
        out['final'].update(fa)
        for arm in ('fixed', 'so3'):
            for st in ('aligned', 'unaligned'):
                clean = [pv[(rid, fa[rid])][st] for rid in ('%s_clean_k%d_%s' % (scene, k, arm) for k in range(5))]
                thr = L.thresholds(cal, scene, arm, st)
                cm = [{'m': L.mean_metric(c, views, 'ssim', -1.0), 'psnr': L.mean_metric(c, views, 'psnr', 0.0)}
                      for c in clean]
                qloo = L.val_qloo(scene, arm, st)
                out['clean'][(scene, arm, st)] = {'q_loo': qloo, 'm_bar': statistics.fmean(x['m'] for x in cm),
                                                  'psnr_mean': statistics.fmean(x['psnr'] for x in cm), 'thr': thr}
                for rid, att in fa.items():
                    if att is None or '_clean_' in rid or not rid.endswith('_' + arm):
                        continue
                    meta, _ = L.run_record(rid, att)
                    comps = [[k_, float(v_)] for k_, v_ in meta['levels_requested'].items()]
                    if len(comps) != 1:
                        raise RuntimeError('%s: not a single-kind run' % rid)
                    tx = pv[(rid, att)][st]
                    q = L.q_run(tx, clean, views)
                    m = L.mean_metric(tx, views, 'ssim', -1.0)
                    cls = 'stable' if q >= min(qloo) else 'degraded'
                    qd = L.qd_run(tx, clean, views)
                    kind, lv = comps[0]
                    poor = False
                    if cls == 'degraded':
                        ql = qlow.get((scene, arm, kind, st))
                        poor = None if ql is None else bool(m <= thr['c_poor'] and float(q) <= float(ql) + thr['w'])
                    out['runs'][(rid, st)] = {'scene': scene, 'arm': arm, 'k': meta['seeds']['machine'], 'comps': comps,
                                              'attempt': att, 'q': q, 'm': m,
                                              'psnr': L.mean_metric(tx, views, 'psnr', 0.0), 'class': cls, 'poor': poor,
                                              'qd': qd, 'depth_class': None if not L.isfin(qd) else
                                              ('stable' if qd >= thr['qd_min'] else 'degraded')}
                    out['cells'].setdefault((scene, arm, kind, st), {}).setdefault(float(lv), []).append(rid)
    return out


def cell(sc, scene, arm, kind, st):
    return L.cell_summary(sc, scene, arm, kind, st)
