"""WP2 v2 s11: local, independent recomputation of the result numbers from the mirrored run files (stdlib only).

Reads only remote-mirror/va/ (the scoring hub; tool's run records were pushed there): per-view metrics
outputs/<scene>/report_<split>/per_view.csv (val: report_val_frozen), the run records outputs/<scene>/runs/<run>/a<N>/
{run_meta.json,status.json}, calibration/calibration.json, val_frozen.json, manifest.lock.json, test_opened.json,
excluded_attempts.json, queue/runlist_s06..s10.json, campaign/progress.txt, levels from data/<scene>/levels.json.

Independent of the remote scoring code (v2_score.py): q per run (plan §6.2, 4-reference sets, leave-one-out for clean refs),
classes, poor (q_low from val_frozen.json, global thresholds from the val calibration on both splits), votes (§6.3),
onset/collapse (§6.4), (b) ΔPSNR / ℓ_tol / crossing (§6.6), (c) depth qd (§6.7), interaction (§7.4). The remote tables
are compared against these values by results_check.py (plan §11: two independent implementations must agree).
Written in s11 (2026-12-04). Nothing here reads sealed/ (test numbers come from the opened copies' report tables).
"""
import csv
import json
import math
import os
import statistics
from fractions import Fraction

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))       # wp2-v2-degradations/
MIR = H  # pub-vamr: the experiment folder is the mirrored va workspace
OUT = os.path.join(MIR, 'outputs')
SCENES = ('fr1', 'fr3')
KINDS = ('pose_rot', 'pose_trans', 'drift_scale', 'drift_yaw', 'blur', 'exposure', 'noise', 'stride')
GEOM = ('pose_rot', 'pose_trans', 'drift_scale', 'drift_yaw')
UNIT = {'pose_rot': '°', 'pose_trans': 'cm', 'drift_scale': '%', 'drift_yaw': '°/m', 'blur': 's', 'exposure': 'EV',
        'noise': 'DN', 'stride': ''}
VOTE_LEAD = 2
PSNR_TOL = 1.0
READ = {}                                                            # path -> sha256 of every input read


def _track(p):
    import hashlib
    with open(p, 'rb') as f:
        READ[os.path.relpath(p, H)] = hashlib.sha256(f.read()).hexdigest()
    return p


def jload(p):
    with open(_track(p)) as f:
        return json.load(f)


def csv_rows(p):
    with open(_track(p), newline='') as f:
        return list(csv.DictReader(f))


def isfin(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def report_dir(scene, split, root=None):
    return os.path.join(root or OUT, scene, 'report_val_frozen' if split == 'val' else 'report_test')


# ------------------------------------------------------------------------------------------------ run set
def planned_runs():
    out = {}
    for st in ('s06', 's07', 's08', 's09', 's10'):
        out[st] = [r['run_id'] for r in jload(os.path.join(OUT, 'queue', 'runlist_%s.json' % st))['runs']]
    return out


def excluded():
    return {(x['run_id'], int(x['attempt'])) for x in jload(os.path.join(OUT, 'excluded_attempts.json'))}


def scene_of(rid):
    return rid.split('_', 1)[0]


def attempts_of(rid):
    d = os.path.join(OUT, scene_of(rid), 'runs', rid)
    return sorted(int(a[1:]) for a in os.listdir(d) if a.startswith('a') and a[1:].isdigit())


def final_attempt(rid, excl):
    """highest attempt with status ok that is not excluded (marker file or excluded_attempts.json)"""
    for a in reversed(attempts_of(rid)):
        d = os.path.join(OUT, scene_of(rid), 'runs', rid, 'a%d' % a)
        if (rid, a) in excl or os.path.exists(os.path.join(d, 'excluded_attempt.json')):
            continue
        sp = os.path.join(d, 'status.json')
        if os.path.exists(sp) and jload(sp).get('ok') is True:
            return a
    return None


def run_record(rid, att):
    d = os.path.join(OUT, scene_of(rid), 'runs', rid, 'a%d' % att)
    return jload(os.path.join(d, 'run_meta.json')), jload(os.path.join(d, 'status.json'))


# ------------------------------------------------------------------------------------------ per-view tables
def per_view(scene, split, root=None):
    """{(run_id, attempt): {score_type: {view: {metric: float}}}}"""
    out = {}
    for r in csv_rows(os.path.join(report_dir(scene, split, root), 'per_view.csv')):
        key = (r['run_id'], int(r['attempt']))
        m = {k: float(r[k]) if r[k] not in ('', 'None', 'nan') else float('nan')
             for k in ('ssim', 'psnr', 'lpips', 'mae', 'rmse', 'absrel', 'cov')}
        out.setdefault(key, {}).setdefault(r['score_type'], {})[r['view']] = m
    return out


def split_views(scene, split):
    sp = jload(os.path.join(MIR, 'data', 'fr1_desk' if scene == 'fr1' else 'fr3_long_office_household', 'split.json'))
    frames = sp['frames'] if isinstance(sp, dict) and 'frames' in sp else sp
    return [f['rgb'] for f in frames if f['split'] == split]


def calibration():
    return jload(os.path.join(OUT, 'calibration', 'calibration.json'))


def thresholds(cal, scene, arm, st):
    c = cal['scenes'][scene][arm][st]['calibration']
    return {k: c[k] for k in ('q_min', 'w', 'c_poor', 'qd_min', 'qd_mae_only_min', 'm_range', 'm_bar', 'psnr_mean')}


# ------------------------------------------------------------------------------------------------ scoring
def q_against(tx, refs, views):
    """exact rational q (Fraction): the plan's rule q >= q_min is then decided without float rounding"""
    return Fraction(sum(1 for v in views if isfin(tx[v]['ssim']) and tx[v]['ssim'] >= min(r[v]['ssim'] for r in refs)),
                    len(views))


def q_run(tx, clean, views):
    return sum((q_against(tx, [clean[r] for r in range(5) if r != c], views) for c in range(5)), Fraction(0)) / 5


def qd_run(tx, clean, views, mae_only=False):
    use = [v for v in views if all(isfin(clean[r][v]['mae']) and isfin(clean[r][v]['cov']) for r in range(5))]
    if not use:
        return float('nan')
    vals = []
    for c in range(5):
        refs = [clean[r] for r in range(5) if r != c]
        ok = 0
        for v in use:
            mx = tx[v]['mae']
            p = isfin(mx) and mx <= max(r[v]['mae'] for r in refs)
            if not mae_only:
                p = p and isfin(tx[v]['cov']) and tx[v]['cov'] >= min(r[v]['cov'] for r in refs)
            ok += 1 if p else 0
        vals.append(ok / len(use))
    return statistics.fmean(vals)


def mean_metric(tx, views, key, nonfin):
    return statistics.fmean(tx[v][key] if isfin(tx[v][key]) else nonfin for v in views)


def vote(classes, poor):
    n = len(classes)
    nS = classes.count('stable')
    nD = classes.count('degraded')
    nP = sum(1 for p in poor if p is True)
    if n == 0:
        v = 'missing'
    elif nS - nD >= VOTE_LEAD:
        v = 'stable'
    elif nD - nS >= VOTE_LEAD:
        v = 'degraded'
    else:
        v = 'mixed'
    dec = n > 0 and all(p is not None for p in poor)
    return {'n': n, 'nS': nS, 'nD': nD, 'nP': nP, 'verdict': v, 'poor': bool(dec and nP - (n - nP) >= VOTE_LEAD),
            'poor_decidable': dec}


def onset_collapse(rows):
    """rows sorted by level: dicts with level, verdict, poor, poor_decidable -> (onset_case, l_S, l_D, collapse_case, l_P)"""
    E = [r for r in sorted(rows, key=lambda r: r['level']) if r['verdict'] != 'missing']
    if not E:
        return ('insufficient', None, None, 'insufficient', None)
    D = [i for i, r in enumerate(E) if r['verdict'] == 'degraded']
    if not D:
        oc, lS, lD = 'not_observed', None, None
    else:
        S = [i for i in range(D[0]) if E[i]['verdict'] == 'stable']
        lD = E[D[0]]['level']
        oc, lS = ('interval', E[S[-1]]['level']) if S else ('at_or_below_smallest', None)
    if not all(r['poor_decidable'] for r in E):
        return (oc, lS, lD, 'pending', None)
    for i in range(len(E) - 1):
        if E[i]['poor'] and E[i + 1]['poor']:
            return (oc, lS, lD, 'collapse', E[i]['level'])
    if E[-1]['poor'] and not any(r['poor'] for r in E[:-1]):
        return (oc, lS, lD, 'strongest_poor_only', None)
    return (oc, lS, lD, 'not_observed', None)


def _rng(vals):
    v = [float(x) for x in vals if isfin(x)]
    return [min(v), max(v)] if v else [None, None]


def onset_full(rows, ceiling):
    """complete §6.4 result in the plan's wording (independent of v2_score; same sentences so the remote csv can be
    compared field by field): onset text, mixed levels in the interval, recovered levels, missing levels, collapse text,
    recovered after collapse. rows: level, verdict, poor, poor_decidable, realized"""
    Lr = sorted(rows, key=lambda r: r['level'])
    missing = [r['level'] for r in Lr if r['verdict'] == 'missing']
    E = [r for r in Lr if r['verdict'] != 'missing']
    out = {'missing_levels': missing, 'mixed_in_interval': [], 'recovered_after_onset': [], 'recovered_after_collapse': []}
    if not E:
        out.update(onset='insufficient evidence (all levels missing)', collapse='insufficient evidence (all levels missing)')
        return out
    D = [i for i, r in enumerate(E) if r['verdict'] == 'degraded']
    if not D:
        top = E[-1]['level']
        t = 'onset not observed within the evaluable tested range; strongest evaluable level %r' % top
        if ceiling is not None and float(top) == float(ceiling):
            t += ' (configured ceiling reached)'
        if any(m > top for m in missing):
            t += '; stronger levels insufficient evidence (missing)'
        out['onset'] = t
    else:
        iD = D[0]
        S = [i for i in range(iD) if E[i]['verdict'] == 'stable']
        if S:
            out['onset'] = 'onset in (%r, %r]' % (E[S[-1]]['level'], E[iD]['level'])
            out['mixed_in_interval'] = [E[i]['level'] for i in range(S[-1] + 1, iD) if E[i]['verdict'] == 'mixed']
        else:
            out['onset'] = 'onset not above the smallest tested level %r (interval (0, %r])' % (E[iD]['level'], E[iD]['level'])
            out['mixed_in_interval'] = [E[i]['level'] for i in range(iD) if E[i]['verdict'] == 'mixed']
        out['recovered_after_onset'] = [E[i]['level'] for i in range(iD + 1, len(E)) if E[i]['verdict'] == 'stable']
    if not all(r['poor_decidable'] for r in E):
        out['collapse'] = 'poor not decidable (q_low not frozen or a repeat lacks it)'
        return out
    iP = next((i for i in range(len(E) - 1) if E[i]['poor'] and E[i + 1]['poor']), None)
    if iP is not None:
        out['collapse'] = 'collapse at %r (two adjacent reproducibly poor levels %r, %r)' % (E[iP]['level'], E[iP]['level'], E[iP + 1]['level'])
        out['recovered_after_collapse'] = [E[i]['level'] for i in range(iP + 1, len(E)) if not E[i]['poor']]
    elif E[-1]['poor'] and not any(r['poor'] for r in E[:-1]) and not any(m > E[-1]['level'] for m in missing):
        out['collapse'] = ('strongest level %r reproducibly poor, but no second level within the ceiling to test '
                           '(stop reason: input bound)' % E[-1]['level'])
    elif E[-1]['poor'] and any(m > E[-1]['level'] for m in missing):
        out['collapse'] = ('strongest evaluable level %r reproducibly poor; stronger levels missing (insufficient evidence)'
                           % E[-1]['level'])
    else:
        pl = [r['level'] for r in E if r['poor']]
        out['collapse'] = 'collapse not observed within the tested range' + \
            ('' if not pl else ' (reproducibly poor but not adjacent: %s)' % pl)
    return out


def psnr_b(rows, clean_psnr):
    """rows: level, psnr list, realized list -> (case, l_tol, crossing, deltas)"""
    L = sorted([r for r in rows if r['psnr']], key=lambda r: r['level'])
    if not L:
        return ('unavailable', None, None, [])
    d = [clean_psnr - statistics.fmean(r['psnr']) for r in L]
    j = -1
    for i in range(len(L)):
        if all(x <= PSNR_TOL for x in d[:i + 1]):
            j = i
        else:
            break
    if j < 0:
        return ('first_exceeds', None, None, d)
    if j == len(L) - 1:
        return ('no_crossing', L[j]['level'], None, d)
    a, b = statistics.fmean(L[j]['realized']), statistics.fmean(L[j + 1]['realized'])
    if a <= 0 or b <= 0 or a == b:
        return ('degenerate', L[j]['level'], None, d)
    t = (PSNR_TOL - d[j]) / (d[j + 1] - d[j])
    return ('interpolated', L[j]['level'], math.exp(math.log(a) + t * (math.log(b) - math.log(a))), d)


Q_LOW = {}                                                            # (scene, arm, kind, st) -> exact val q_low


def score(split, root=None):
    """independent scoring of every main-role run of both scenes -> dict. poor uses q_low recomputed here from the
    final validation run set (plan §6.2: min q over the successful repeats of the cell), never the frozen file; the
    frozen value is compared by results_check.py"""
    if split == 'test' and not Q_LOW:
        score('val', root)
    cal = calibration()
    out = {'runs': {}, 'cells': {}, 'clean': {}, 'q_low': {}}
    out_qloo = {}
    pend = []
    for scene in SCENES:
        views = split_views(scene, split)
        pv = per_view(scene, split, root)
        sv = jload(os.path.join(report_dir(scene, split, root), 'scores_%s.json' % split))['runs']
        for arm in ('fixed', 'so3'):
            for st in ('aligned', 'unaligned'):
                clean = []
                for k in range(5):
                    rid = '%s_clean_k%d_%s' % (scene, k, arm)
                    clean.append(pv[(rid, sv[rid]['attempt'])][st])
                thr = thresholds(cal, scene, arm, st)
                cm = [{'m': mean_metric(c, views, 'ssim', -1.0), 'psnr': mean_metric(c, views, 'psnr', 0.0),
                       'lpips': mean_metric(c, views, 'lpips', 1.0)} for c in clean]
                qloo = [q_against(clean[c], [clean[r] for r in range(5) if r != c], views) for c in range(5)]
                out_qloo[(scene, arm, st)] = qloo if split == 'val' else val_qloo(scene, arm, st)
                out['clean'][(scene, arm, st)] = {
                    'q_loo': qloo,
                    'm_bar': statistics.fmean(x['m'] for x in cm), 'psnr_mean': statistics.fmean(x['psnr'] for x in cm),
                    'lpips_mean': statistics.fmean(x['lpips'] for x in cm), 'thr': thr}
                for rid, r in sv.items():
                    if r['arm'] != arm or '_clean_' in rid:
                        continue
                    tx = pv[(rid, r['attempt'])][st]
                    q = q_run(tx, clean, views)
                    m = mean_metric(tx, views, 'ssim', -1.0)
                    q_min = min(out_qloo[(scene, arm, st)])                      # exact q_min (Fraction)
                    cls = 'stable' if q >= q_min else 'degraded'
                    qd = qd_run(tx, clean, views)
                    rec = {'scene': scene, 'arm': arm, 'k': r['k'], 'comps': r['comps'], 'attempt': r['attempt'], 'q': q,
                           'm': m, 'psnr': mean_metric(tx, views, 'psnr', 0.0), 'lpips': mean_metric(tx, views, 'lpips', 1.0),
                           'class': cls, 'poor': None, 'qd': qd, 'qd_mae_only': qd_run(tx, clean, views, mae_only=True),
                           'depth_class': None if not isfin(qd) else ('stable' if qd >= thr['qd_min'] else 'degraded')}
                    out['runs'][(rid, st)] = rec
                    pend.append((rid, st, thr))
    if split == 'val':                                                 # q_low per cell (single-kind runs, final set)
        for (rid, st), r in out['runs'].items():
            if len(r['comps']) == 1:
                key = (r['scene'], r['arm'], r['comps'][0][0], st)
                Q_LOW[key] = min(Q_LOW.get(key, r['q']), r['q'])
    out['q_low'] = dict(Q_LOW)
    for rid, st, thr in pend:
        r = out['runs'][(rid, st)]
        if r['class'] == 'stable':
            r['poor'] = False
        elif len(r['comps']) == 1:
            ql = Q_LOW.get((r['scene'], r['arm'], r['comps'][0][0], st))
            if ql is not None:
                r['poor'] = bool(r['m'] <= thr['c_poor'] and float(r['q']) <= float(ql) + thr['w'])
    # level cells (single-kind runs)
    for (rid, st), r in out['runs'].items():
        if len(r['comps']) != 1:
            continue
        kind, lv = r['comps'][0]
        out['cells'].setdefault((r['scene'], r['arm'], kind, st), {}).setdefault(float(lv), []).append(rid)
    return out


VAL_QLOO = {}


def val_qloo(scene, arm, st):
    """exact val q_LOO of the 5 clean refs (the calibration's q_min is their minimum; test uses it unchanged)"""
    if not VAL_QLOO:
        for sc_ in SCENES:
            views = split_views(sc_, 'val')
            pv = per_view(sc_, 'val')
            sv = jload(os.path.join(report_dir(sc_, 'val'), 'scores_val.json'))['runs']
            for a in ('fixed', 'so3'):
                for t in ('aligned', 'unaligned'):
                    cl = [pv[('%s_clean_k%d_%s' % (sc_, k, a), sv['%s_clean_k%d_%s' % (sc_, k, a)]['attempt'])][t]
                          for k in range(5)]
                    VAL_QLOO[(sc_, a, t)] = [q_against(cl[c], [cl[r] for r in range(5) if r != c], views)
                                             for c in range(5)]
    return VAL_QLOO[(scene, arm, st)]


def realized(rid, att, kind):
    m, _ = run_record(rid, att)
    return m['levels_realized'][kind]['l_hat']


def cell_summary(sc, scene, arm, kind, st):
    """rows per level for one cell with votes, ΔSSIM/ΔPSNR and the onset/collapse/(b)/(c) results"""
    cl = sc['clean'][(scene, arm, st)]
    rows = []
    for lv, rids in sorted(sc['cells'].get((scene, arm, kind, st), {}).items()):
        R = sorted((sc['runs'][(x, st)] for x in rids), key=lambda r: r['k'])
        ids = sorted(rids, key=lambda x: sc['runs'][(x, st)]['k'])
        vt = vote([r['class'] for r in R], [r['poor'] for r in R])
        dv = vote([r['depth_class'] for r in R if r['depth_class'] is not None], [False] * len(R))
        rows.append(dict(vt, level=lv, ks=[r['k'] for r in R], q=[r['q'] for r in R], classes=[r['class'] for r in R],
                         psnr=[r['psnr'] for r in R], m=[r['m'] for r in R],
                         realized=[realized(x, sc['runs'][(x, st)]['attempt'], kind) for x in ids],
                         d_ssim=cl['m_bar'] - statistics.fmean(r['m'] for r in R),
                         d_psnr=cl['psnr_mean'] - statistics.fmean(r['psnr'] for r in R),
                         depth_verdict=dv['verdict'], run_ids=ids))
    oc = onset_collapse(rows)
    dc = onset_collapse([dict(r, verdict=r['depth_verdict'], poor=False, poor_decidable=True) for r in rows])
    b = psnr_b(rows, cl['psnr_mean'])
    ceil = float(jload(os.path.join(MIR, 'data', 'fr1_desk' if scene == 'fr1' else 'fr3_long_office_household',
                                    'levels.json'))['kinds'][kind]['levels'][-1])
    full = onset_full(rows, ceil)
    dfull = onset_full([dict(r, verdict=r['depth_verdict'], poor=False, poor_decidable=False) for r in rows], ceil)
    return {'rows': rows, 'onset': oc, 'depth': dc, 'b': b, 'full': full, 'depth_full': dfull}


def joint_axes(sc_val):
    """§7.4 axes from the fr1 fixed coarse grid (k 0, 1), primary score, validation: (ℓ[jS], ℓ[jD]) / (ℓ[jD-1], ℓ[jD])
    (jD = 0 -> (ℓ[0], ℓ[1])) / (ℓ[4], ℓ[5]) -> {kind: (low, high, flag)}"""
    lv_json = jload(os.path.join(MIR, 'data', 'fr1_desk', 'levels.json'))['kinds']
    out = {}
    for kind in ('pose_rot', 'pose_trans', 'blur', 'exposure', 'noise'):
        lv = [float(x) for x in lv_json[kind]['levels']]
        cells = sc_val['cells'][('fr1', 'fixed', kind, 'aligned')]
        V = []
        for l in lv:
            R = [sc_val['runs'][(x, 'aligned')] for x in cells.get(l, []) if sc_val['runs'][(x, 'aligned')]['k'] in (0, 1)]
            V.append(vote([r['class'] for r in R], [None] * len(R))['verdict'])
        jD = next((j for j, v in enumerate(V) if v == 'degraded'), None)
        jS = None if jD is None else next((j for j in range(jD - 1, -1, -1) if V[j] == 'stable'), None)
        if jD is not None and jS is not None:
            out[kind] = (lv[jS], lv[jD], 'last tolerated / first degraded')
        elif jD is not None:
            out[kind] = (lv[0], lv[1], 'no tolerated level') if jD == 0 else (lv[jD - 1], lv[jD], 'no tolerated level')
        else:
            out[kind] = (lv[4], lv[5], 'no degraded level')
    return out


PAIRS = (('pose_rot', 'blur'), ('pose_trans', 'blur'), ('exposure', 'noise'))


def interaction(sc, split):
    """fr1 §7.4 with axes recomputed from the validation coarse grid (joint_axes) -> ({cell: (I0, I1, verdict)}, m_range,
    axes, quartet problems). Quartet runs must be final ok runs with both seeds = k; the clean run likewise."""
    sc_val = sc if split == 'val' else score('val')
    axes = joint_axes(sc_val)
    m_range = thresholds(calibration(), 'fr1', 'fixed', 'aligned')['m_range']
    st = 'aligned'
    probs = []

    def m(rid, k):
        r = sc['runs'].get((rid, st))
        if r is None:
            return None
        meta, stat = run_record(rid, r['attempt'])
        if stat.get('ok') is not True or meta['seeds'] != {'machine': k, 'train_cameras_sampling': k} or r['k'] != k:
            probs.append(rid)
        return r['m']

    def name(comps, k):
        parts = '__'.join('%s_%s' % (kd, fmt_level_id(kd, lv)) for kd, lv in sorted(comps))
        return 'fr1_%s_k%d_fixed' % (parts, k)

    clean_m = {}
    for k in (0, 1):
        rid = 'fr1_clean_k%d_fixed' % k
        clean_m[k] = per_view_m(sc, rid, split)
        sv = jload(os.path.join(report_dir('fr1', split), 'scores_%s.json' % split))['runs']
        meta, stat = run_record(rid, sv[rid]['attempt'])
        if meta['seeds'] != {'machine': k, 'train_cameras_sampling': k}:
            probs.append(rid)
    out = {}
    for A, B in PAIRS:
        for ia in ('low', 'high'):
            for ib in ('low', 'high'):
                la, lb = axes[A][0 if ia == 'low' else 1], axes[B][0 if ib == 'low' else 1]
                I = []
                for k in (0, 1):
                    mA, mB, mAB = m(name([(A, la)], k), k), m(name([(B, lb)], k), k), m(name([(A, la), (B, lb)], k), k)
                    if None in (mA, mB, mAB):
                        I.append(None)
                        continue
                    c = clean_m[k]
                    I.append((c - mAB) - ((c - mA) + (c - mB)))
                det = all(x is not None and abs(x) > m_range for x in I) and (I[0] > 0) == (I[1] > 0)
                out[(A, la, ia, B, lb, ib)] = (I[0], I[1], ('greater' if I[0] > 0 else 'smaller') if det else 'none')
    return out, m_range, axes, probs


CLEAN_M = {}


def per_view_m(sc, rid, split):
    key = (rid, split)
    if key not in CLEAN_M:
        scene = scene_of(rid)
        sv = jload(os.path.join(report_dir(scene, split), 'scores_%s.json' % split))['runs']
        pv = per_view(scene, split)
        CLEAN_M[key] = mean_metric(pv[(rid, sv[rid]['attempt'])]['aligned'], split_views(scene, split), 'ssim', -1.0)
    return CLEAN_M[key]


def fmt_level_id(kind, lv):
    """run-id spelling of a level (v2_runs.make_run_id: '.3g' with p for the point, unit suffix)"""
    suf = {'pose_rot': 'deg', 'pose_trans': 'cm', 'drift_scale': 'pct', 'drift_yaw': 'degpm', 'blur': 's',
           'exposure': 'ev', 'noise': 'dn', 'stride': ''}[kind]
    s = ('%d' % lv) if kind == 'stride' else format(float(lv), '.3g')
    return s.replace('.', 'p') + suf
