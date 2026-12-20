"""wp2-replica s06: shared readers and cell formats for the result tables (stdlib only, local, read-only).

Reads the REMOTE report tables (made by the reviewed s04 code) from the local mirrors:
  Replica: wp2-replica/remote-mirror/va/outputs/<scene>/report_{val_frozen,test}/  (room0, office0)
  WP2 v2:  wp2-v2-degradations/remote-mirror/va/outputs/<scene>/report_{val_frozen,test}/  (fr3, fr1; mirror = va, sha256
           list refine-logs/s06_v2_sources.sha256)
Every file read is recorded with its sha256 in READ (relative to the vamr/ root), so tables can cite their sources.
Cell formats follow WP2 v2 scripts/s11_results_tables.py (onset/collapse/(b)/(c) cells) so v2 numbers print the same way.
Written in s06 (2026-12-06). Never reads sealed/.
"""
import csv
import hashlib
import json
import math
import os
import statistics

H = os.environ.get('S06_H') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # wp2-replica/ (S06_H: test copy)
ROOT = os.path.dirname(H)                                                # vamr/
MIR = {'replica': H,  # pub-vamr layout: experiments/<name>/ = mirrored va workspace
       'v2': os.path.join(ROOT, 'wp2-v2-degradations')}


def _mirror_rel(p):
    """pub-vamr: path relative to its mirror root (the original split the path at the mirror prefix)."""
    for r in sorted(MIR.values(), key=len, reverse=True):
        if os.path.abspath(p).startswith(os.path.abspath(r) + os.sep):
            return os.path.relpath(p, r)
    return p
REPLICA = ('room0', 'office0')
TUM = ('fr3', 'fr1')
KINDS = ('pose_rot', 'pose_trans', 'blur', 'exposure')
GEOM = ('pose_rot', 'pose_trans')
UNIT = {'pose_rot': '°', 'pose_trans': 'cm', 'blur': 's', 'exposure': 'EV'}
SCENE_DIR = {'room0': 'room0', 'office0': 'office0', 'fr1': 'fr1_desk', 'fr3': 'fr3_long_office_household'}
READ = {}
CUR = set()                                   # paths read (or served from cache) since the last CUR.clear()


def src(scene):
    return 'v2' if scene in TUM else 'replica'


def mir(scene):
    return MIR[src(scene)]


def _track(p):
    rel = os.path.relpath(p, ROOT)
    with open(p, 'rb') as f:
        READ[rel] = hashlib.sha256(f.read()).hexdigest()
    CUR.add(rel)
    return p


_CACHE_PATHS = {}


def _cached(cache, key, build):
    """cache with path bookkeeping: a cache hit re-adds the files the entry was built from to CUR"""
    if key not in cache:
        before = set(CUR)
        CUR.clear()
        cache[key] = build()
        _CACHE_PATHS[(id(cache), key)] = set(CUR)
        CUR.update(before)
    CUR.update(_CACHE_PATHS[(id(cache), key)])
    return cache[key]


def jload(p):
    with open(_track(p)) as f:
        return json.load(f)


def csv_rows(p):
    with open(_track(p), newline='') as f:
        return list(csv.DictReader(f))


def isfin(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def rdir(scene, split):
    return os.path.join(mir(scene), 'outputs', scene, 'report_val_frozen' if split == 'val' else 'report_test')


_REP = {}


def rep(scene, split):
    """remote report tables of one scene/split: oc[(arm, kind, st)], levels[(arm, kind, st)] (sorted by level), traj{run_id}"""
    return _cached(_REP, (scene, split), lambda: _rep_build(scene, split))


def _rep_build(scene, split):
    if True:
        d = rdir(scene, split)
        oc = {(r['arm'], r['kind'], r['score_type']): r for r in csv_rows(os.path.join(d, 'onset_collapse.csv'))}
        lv_ = {}
        for r in csv_rows(os.path.join(d, 'levels.csv')):
            lv_.setdefault((r['arm'], r['kind'], r['score_type']), []).append(r)
        for k in lv_:
            lv_[k].sort(key=lambda r: float(r['level']))
        traj = {r['run_id']: r for r in csv_rows(os.path.join(d, 'trajectory.csv'))}
        scores = jload(os.path.join(d, 'scores_%s.json' % split))
        return {'oc': oc, 'levels': lv_, 'traj': traj, 'scores': scores}


_PV = {}


def per_view(scene, split):
    """{(run_id, attempt): {score_type: {view: {metric: float}}}}"""
    return _cached(_PV, (scene, split), lambda: _pv_build(scene, split))


def _pv_build(scene, split):
    if True:
        out = {}
        for r in csv_rows(os.path.join(rdir(scene, split), 'per_view.csv')):
            m = {k: float(r[k]) if r[k] not in ('', 'None', 'nan') else float('nan')
                 for k in ('ssim', 'psnr', 'lpips', 'mae', 'rmse', 'absrel', 'cov')}
            out.setdefault((r['run_id'], int(r['attempt'])), {}).setdefault(r['score_type'], {})[r['view']] = m
        return out


def views(scene, split):
    sp = jload(os.path.join(mir(scene), 'data', SCENE_DIR[scene], 'split.json'))
    fr = sp['frames'] if isinstance(sp, dict) and 'frames' in sp else sp
    return [f['rgb'] for f in fr if f['split'] == split]


def calibration(scene):
    return jload(os.path.join(mir(scene), 'outputs', 'calibration', 'calibration.json'))


def cal_of(scene, arm, st='aligned'):
    return calibration(scene)['scenes'][scene][arm][st]['calibration']


def levels_json(scene):
    return jload(os.path.join(mir(scene), 'data', SCENE_DIR[scene], 'levels.json'))


def coarse_levels(scene, kind):
    return [float(x) for x in levels_json(scene)['kinds'][kind]['levels']]


def mean_metric(tx, vw, key, nonfin):
    return statistics.fmean(tx[v][key] if isfin(tx[v][key]) else nonfin for v in vw)


def clean_ids(scene, arm):
    return ['%s_clean_k%d_%s' % (scene, k, arm) for k in range(5)]


def clean_metrics(scene, arm, split, st='aligned'):
    """per clean reference k 0..4: mean SSIM / PSNR / LPIPS / depth coverage over the split's views (v2 §6 conventions:
    non-finite SSIM -1, PSNR 0, LPIPS 1; coverage: finite values only)"""
    sv = rep(scene, split)['scores']['runs']
    pv = per_view(scene, split)
    vw = views(scene, split)
    out = []
    for rid in clean_ids(scene, arm):
        tx = pv[(rid, sv[rid]['attempt'])][st]
        cov = [tx[v]['cov'] for v in vw if isfin(tx[v]['cov'])]
        out.append({'ssim': mean_metric(tx, vw, 'ssim', -1.0), 'psnr': mean_metric(tx, vw, 'psnr', 0.0),
                    'lpips': mean_metric(tx, vw, 'lpips', 1.0), 'cov': statistics.fmean(cov) if cov else float('nan')})
    return out


def run_cov(scene, split, rid, st='aligned'):
    sv = rep(scene, split)['scores']['runs']
    tx = per_view(scene, split)[(rid, sv[rid]['attempt'])][st]
    cov = [tx[v]['cov'] for v in views(scene, split) if isfin(tx[v]['cov'])]
    return statistics.fmean(cov) if cov else float('nan')


def fmt_level_id(kind, lv_):
    """run-id spelling of a level (v2_runs.make_run_id: '.3g' with p for the point, unit suffix)"""
    suf = {'pose_rot': 'deg', 'pose_trans': 'cm', 'blur': 's', 'exposure': 'ev'}[kind]
    return format(float(lv_), '.3g').replace('.', 'p') + suf


def level_run_ids(scene, arm, kind, row):
    """run ids of one levels.csv row (k from its k_ok list)"""
    return ['%s_%s_%s_k%d_%s' % (scene, kind, fmt_level_id(kind, row['level']), k, arm) for k in json.loads(row['k_ok'])]


def run_meta(scene, rid, att):
    return jload(os.path.join(mir(scene), 'outputs', scene, 'runs', rid, 'a%d' % att, 'run_meta.json'))


def aux_of(scene, split, arm, kind, row):
    """derived auxiliary axis of one level row: mean over its repeats of d̄ (px, pose kinds: pert_stats
    d_bar_px_all_train) or the mean blur displacement (px, blur: mean_blur_px_mean_over_frames); None for exposure"""
    key = {'pose_rot': 'd_bar_px_all_train', 'pose_trans': 'd_bar_px_all_train',
           'blur': 'mean_blur_px_mean_over_frames'}.get(kind)
    if key is None:
        return None
    sv = rep(scene, split)['scores']['runs']
    vals = []
    for rid in level_run_ids(scene, arm, kind, row):
        m = run_meta(scene, rid, sv[rid]['attempt'])
        vals.append(float(m['pert_stats']['components'][kind][key]))
    return statistics.fmean(vals)


# ------------------------------------------------------------------------------------------------ cell formats
W = {
    'en': {'mixed_in': ' · mixed %s', 'nobs': 'not observed', 'nobs_to': 'not observed up to %s',
           'strong_only': '%s poor (strongest level only)', 'first_exceeds': 'smallest level > 1 dB',
           'no_cross': 'not exceeded (ℓ_tol %s)', 'interp': '%s (ℓ_tol %s)', 'stable': 'stable', 'degraded': 'degraded',
           'mixed': 'mixed', 'missing': 'missing', 'aligned': 'aligned', 'unaligned': 'unaligned', 'lower': 'lower',
           'same': 'same level', 'higher': 'higher', 'brackets': 'brackets the crossing', 'c_nobs': '(c) not observed',
           'a_nobs': '(a) not observed', 'b_none': '(b) not crossed', 'b_first': '(b) below the smallest level',
           'total': 'total'},
    'zh': {'mixed_in': ' · 混合 %s', 'nobs': '未观察到', 'nobs_to': '到 %s 未观察到', 'strong_only': '%s poor（仅最强档）',
           'first_exceeds': '最小档已 > 1 dB', 'no_cross': '未超过（ℓ_tol %s）', 'interp': '%s（ℓ_tol %s）', 'stable': '稳定',
           'degraded': '下降', 'mixed': '混合', 'missing': '缺失', 'aligned': '对齐', 'unaligned': '不对齐', 'lower': '低于',
           'same': '同档', 'higher': '高于', 'brackets': '区间跨过交点', 'c_nobs': '(c) 未观察到', 'a_nobs': '(a) 未观察到',
           'b_none': '(b) 未超过', 'b_first': '(b) 低于最小档', 'total': '合计'},
}


def sep(h):
    return '|' + '---|' * (h.count('|') - 1)


def lv(x):
    return '%g' % float(x)


def f3(x):
    return '%.3f' % x


def f4(x):
    return '%.4f' % x


def g3(x):
    return '%.3g' % x


def onset_cell(r, lang):
    w = W[lang]
    case = r['onset_case']
    mixed = json.loads(r['mixed_in_interval'])
    mx = (w['mixed_in'] % ', '.join(lv(x) for x in mixed)) if mixed else ''
    if case == 'interval':
        return '(%s, %s]%s' % (lv(r['l_S']), lv(r['l_D']), mx)
    if case == 'at_or_below_smallest':
        return '≤ %s%s' % (lv(r['l_D']), mx)
    if case == 'not_observed':
        top = max(float(x[0]) for x in json.loads(r['votes']) if x[4] != 'missing')
        return w['nobs_to'] % lv(top)
    return case


def collapse_cell(r, lang):
    w = W[lang]
    c = r['collapse_case']
    if c == 'collapse':
        return lv(r['l_P'])
    if c == 'strongest_poor_only':
        return w['strong_only'] % lv(json.loads(r['votes'])[-1][0])
    if c == 'not_observed':
        return w['nobs']
    return c


def depth_parse(text):
    """remote depth_onset text -> (case, l_S, l_D)"""
    t = text
    if t.startswith('onset in ('):
        a, b = t[len('onset in ('):-1].split(', ')
        return 'interval', float(a), float(b)
    if t.startswith('onset not above the smallest tested level'):
        return 'at_or_below_smallest', None, float(t.split('level ')[1].split(' ')[0])
    if t.startswith('onset not observed'):
        return 'not_observed', None, None
    return 'other', None, None


def depth_cell(text, lang):
    t = text
    case, a, b = depth_parse(t)
    if case == 'interval':
        return '(%s, %s]' % (lv(a), lv(b))
    if case == 'at_or_below_smallest':
        return '≤ %s' % lv(b)
    if case == 'not_observed':
        return W[lang]['nobs_to'] % lv(t.split('strongest evaluable level ')[1].split(' ')[0].rstrip(';'))
    return t


def b_of(r):
    return json.loads(r['psnr_b'])


def b_cell(r, lang):
    b = b_of(r)
    w = W[lang]
    if b['case'] == 'interpolated':
        return w['interp'] % (g3(b['crossing']), lv(b['l_tol']))
    if b['case'] == 'first_exceeds':
        return w['first_exceeds']
    if b['case'] in ('no_crossing', 'not_exceeded'):
        return w['no_cross'] % lv(b['l_tol'])
    return b['case']


def verdict_cell(row, lang):
    """(a) verdict of one level row with its counts: 'degraded 0/2/2' = nS/nD/nP"""
    return '%s %s/%s/%s' % (W[lang][row['verdict']], row['nS'], row['nD'], row['nP'])


def vv(a, b):
    """val ‖ test"""
    return '%s ‖ %s' % (a, b)


def sha_list(paths, lang='en'):
    """'name sha256[:12]' for files (relative to vamr/) that were read; per-run run_meta.json files are summarised as
    a count + sha256 of their sorted 'path sha256' list, printed in full with its construction rule (s08 audit A9:
    the per-file values are in refine-logs/s06_v2_sources.sha256, the aggregate is not)"""
    ps = sorted(p for p in paths if p in READ)
    rm = [p for p in ps if p.endswith('/run_meta.json')]
    out = ['`%s` %s…' % (_mirror_rel(p), READ[p][:12]) for p in ps if p not in rm]
    if rm:
        dig = hashlib.sha256(''.join('%s %s\n' % (p, READ[p]) for p in rm).encode()).hexdigest()
        if lang == 'zh':
            out.append('%d 个 run 记录 `outputs/<scene>/runs/*/a*/run_meta.json`（列表摘要，完整值 %s = 对这些文件按路径排序的 '
                       '`wp2-v2-degradations/remote-mirror/va/<路径> <sha256>` 行（每行以换行结尾）求 sha256；逐个文件的值在清单中）'
                       % (len(rm), dig))
        else:
            out.append('%d run records `outputs/<scene>/runs/*/a*/run_meta.json` (list digest, full value %s = sha256 of the '
                       'path-sorted lines `wp2-v2-degradations/remote-mirror/va/<path> <sha256>`, each ending in a newline; '
                       'per-file values in the manifest)' % (len(rm), dig))
    return ', '.join(out)
