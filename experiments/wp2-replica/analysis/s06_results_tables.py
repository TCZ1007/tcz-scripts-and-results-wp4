"""wp2-replica s06: the Replica-only tables and facts of the result documents (stdlib only, local, read-only).

  python3 scripts/s06_results_tables.py [--lang en|zh]      prints every table (markdown)
  import: tables(lang) -> {name: [lines]}, facts() -> {key: str}
Values printed are the REMOTE report tables (outputs/<scene>/report_val_frozen/ and report_test/, reviewed s04 code) and
the lock / calibration / run records of the va mirror; results_check.py recomputes the scoring independently
(s06_results_lib.py). Written in s06 (2026-12-06). Never reads sealed/.
"""
import argparse
import hashlib
import datetime as dt
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s06_common as C  # noqa: E402
import s06_results_lib as L  # noqa: E402

OUT = os.path.join(C.MIR['replica'], 'outputs')
HDR = {
    'en': {
        'runs': '| scene | clean refs | coarse fixed | so3 pairs | planned | final ok | ok at attempt 1 | failures |',
        'lock': '| file | sha256 | time (CET) |',
        'cal': '| scene | arm | q_min | w | c_poor | m_range | val clean SSIM | val clean PSNR (dB) | val clean LPIPS | test clean SSIM | test clean PSNR (dB) | test clean LPIPS |',
        'main': '| arm | κ | score | unit | (a) onset val ‖ test | (a) collapse val ‖ test | (b) PSNR −1 dB val ‖ test | (c) depth onset val ‖ test |',
        'levels': '| arm | κ | level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |',
        'smallest': '| scene | κ | smallest level | Replica probe start ℓ0 (record only) | val q per repeat | val (a) | val ΔSSIM | val ΔPSNR (dB) | test (a) | test ΔPSNR (dB) |',
        'files': '| file | sha256 |',
    },
    'zh': {
        'runs': '| 场景 | 干净参照 | 粗网格 fixed | so3 配对 | 计划 | 最终成功 | 第 1 次尝试成功 | 失败 |',
        'lock': '| 文件 | sha256 | 时间（CET） |',
        'cal': '| 场景 | arm | q_min | w | c_poor | m_range | val 干净 SSIM | val 干净 PSNR（dB） | val 干净 LPIPS | test 干净 SSIM | test 干净 PSNR（dB） | test 干净 LPIPS |',
        'main': '| arm | κ | 分数 | 单位 | (a) onset val ‖ test | (a) collapse val ‖ test | (b) PSNR −1 dB val ‖ test | (c) 深度 onset val ‖ test |',
        'levels': '| arm | κ | 档位 | 实测 ℓ̂（最小–最大） | 辅助轴 px（派生量） | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR（dB）val ‖ test | (c) val ‖ test |',
        'smallest': '| 场景 | κ | 最小档 | Replica 探测起点 ℓ0（只记录） | val 每次重复的 q | val (a) | val ΔSSIM | val ΔPSNR（dB） | test (a) | test ΔPSNR（dB） |',
        'files': '| 文件 | sha256 |',
    },
}
CET = dt.timezone(dt.timedelta(hours=1))


def cet(s):
    return dt.datetime.strptime(s, '%Y-%m-%dT%H:%M:%S%z').astimezone(CET).strftime('%Y-%m-%d %H:%M:%S')


def o(*p):
    return os.path.join(OUT, *p)


def sha(p):
    C._track(p)
    return C.READ[os.path.relpath(p, C.ROOT)]


# --------------------------------------------------------------------------------------------------- runs
def run_facts():
    plan = L.planned_runs()['s05']
    excl = L.excluded()
    man = C.jload(o('manifest.lock.json'))
    mrow = {r['run_id']: r for r in man['runs']}
    per = {}
    for sc in C.REPLICA:
        ids = [r for r in plan if r.startswith(sc + '_')]
        ok = first = fail = 0
        for rid in ids:
            a = L.final_attempt(rid, excl)
            m = mrow.get(rid)
            if a is not None and m and m['status'] == 'ok' and m['attempt'] == a:
                ok += 1
                first += 1 if a == 1 and L.attempts_of(rid) == [1] else 0
            else:
                fail += 1
        per[sc] = {'clean': sum(1 for r in ids if '_clean_' in r),
                   'coarse': sum(1 for r in ids if '_clean_' not in r and r.endswith('_fixed')),
                   'so3': sum(1 for r in ids if '_clean_' not in r and r.endswith('_so3')),
                   'planned': len(ids), 'ok': ok, 'first': first, 'fail': fail}
    return per, man


def runs_table(lang):
    per, _ = run_facts()
    h = HDR[lang]['runs']
    lines = [h, C.sep(h)]
    keys = ('clean', 'coarse', 'so3', 'planned', 'ok', 'first', 'fail')
    for sc in C.REPLICA:
        lines.append('| %s | %s |' % (sc, ' | '.join('%d' % per[sc][k] for k in keys)))
    lines.append('| %s | %s |' % (C.W[lang]['total'], ' | '.join('%d' % sum(per[s][k] for s in per) for k in keys)))
    return lines


# --------------------------------------------------------------------------------------------------- locks
def lock_rows():
    cl = C.jload(o('calibration', 'calibration.lock.json'))
    vf = C.jload(o('val_frozen.json'))
    man = C.jload(o('manifest.lock.json'))
    to = C.jload(o('test_opened.json'))
    cj = C.jload(o('calibration', 'calibration.json'))       # s08 (audit A5-1): each file's own creation time
    return [('outputs/calibration/calibration.json', sha(o('calibration', 'calibration.json')), cet(cj['created'])),
            ('outputs/calibration/calibration.lock.json', sha(o('calibration', 'calibration.lock.json')), cet(cl['created'])),
            ('outputs/rules.json', sha(o('rules.json')), '—'),
            ('outputs/val_frozen.json', sha(o('val_frozen.json')), cet(vf['created'])),
            ('outputs/manifest.lock.json', sha(o('manifest.lock.json')), cet(man['created'])),
            ('outputs/test_opened.json', sha(o('test_opened.json')), cet(to['time']))]


def lock_table(lang):
    h = HDR[lang]['lock']
    return [h, C.sep(h)] + ['| `%s` | `%s` | %s |' % r for r in lock_rows()]


# --------------------------------------------------------------------------------------------- calibration
def cal_values(scene, arm):
    c = C.cal_of(scene, arm)
    v = C.clean_metrics(scene, arm, 'val')
    t = C.clean_metrics(scene, arm, 'test')
    m = lambda xs, k: statistics.fmean(x[k] for x in xs)  # noqa: E731
    return c, {k: m(v, k) for k in ('ssim', 'psnr', 'lpips', 'cov')}, {k: m(t, k) for k in ('ssim', 'psnr', 'lpips', 'cov')}, v, t


def cal_table(lang):
    h = HDR[lang]['cal']
    lines = [h, C.sep(h)]
    for sc in C.REPLICA:
        for arm in ('fixed', 'so3'):
            c, v, t, _, _ = cal_values(sc, arm)
            lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                sc, arm, C.f3(c['q_min']), C.f3(c['w']), C.f4(c['c_poor']), C.f4(c['m_range']), C.f4(c['m_bar']),
                C.f3(c['psnr_mean']), C.f4(v['lpips']), C.f4(t['ssim']), C.f3(t['psnr']), C.f4(t['lpips'])))
    return lines


# ------------------------------------------------------------------------------------------------ main table
def cells(scene):
    for arm in ('fixed', 'so3'):
        for kind in (C.KINDS if arm == 'fixed' else C.GEOM):
            for st in (('aligned', 'unaligned') if kind in C.GEOM else ('aligned',)):
                yield arm, kind, st


def main_table(scene, lang):
    h = HDR[lang]['main']
    lines = [h, C.sep(h)]
    rv, rt = C.rep(scene, 'val'), C.rep(scene, 'test')
    for arm, kind, st in cells(scene):
        a, b = rv['oc'][(arm, kind, st)], rt['oc'][(arm, kind, st)]
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
            arm, kind, C.W[lang][st], C.UNIT[kind], C.vv(C.onset_cell(a, lang), C.onset_cell(b, lang)),
            C.vv(C.collapse_cell(a, lang), C.collapse_cell(b, lang)), C.vv(C.b_cell(a, lang), C.b_cell(b, lang)),
            C.vv(C.depth_cell(a['depth_onset'], lang), C.depth_cell(b['depth_onset'], lang))))
    return lines


def levels_table(scene, lang):
    """primary (aligned) score, every level of every cell"""
    h = HDR[lang]['levels']
    lines = [h, C.sep(h)]
    rv, rt = C.rep(scene, 'val'), C.rep(scene, 'test')
    for arm in ('fixed', 'so3'):
        for kind in (C.KINDS if arm == 'fixed' else C.GEOM):
            for a, b in zip(rv['levels'][(arm, kind, 'aligned')], rt['levels'][(arm, kind, 'aligned')]):
                assert a['level'] == b['level']
                aux = C.aux_of(scene, 'val', arm, kind, a)
                lines.append('| %s | %s | %s | %s–%s | %s | %s/%s/%s %s | %s/%s/%s %s | %s | %s | %s |' % (
                    arm, kind, C.lv(a['level']), C.g3(float(a['realized_min'])), C.g3(float(a['realized_max'])),
                    '—' if aux is None else C.g3(aux), a['nS'], a['nD'], a['nP'], C.W[lang][a['verdict']],
                    b['nS'], b['nD'], b['nP'], C.W[lang][b['verdict']], C.f4(float(a['delta_ssim'])),
                    C.vv(C.f3(float(a['delta_psnr'])), C.f3(float(b['delta_psnr']))),
                    C.vv(C.W[lang][a['depth_verdict']], C.W[lang][b['depth_verdict']])))
    return lines


def smallest_table(lang):
    h = HDR[lang]['smallest']
    lines = [h, C.sep(h)]
    for sc in C.REPLICA:
        lj = C.levels_json(sc)
        for kind in C.KINDS:
            v = C.rep(sc, 'val')['levels'][('fixed', kind, 'aligned')][0]
            t = C.rep(sc, 'test')['levels'][('fixed', kind, 'aligned')][0]
            l0 = lj['kinds'][kind]['record_only']['replica_l0']
            lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                sc, kind, C.lv(v['level']), C.g3(l0), ', '.join(C.f3(x) for x in json.loads(v['q'])),
                C.verdict_cell(v, lang), C.f4(float(v['delta_ssim'])), C.f3(float(v['delta_psnr'])),
                C.verdict_cell(t, lang), C.f3(float(t['delta_psnr']))))
    return lines


FILES = ['outputs/calibration/calibration.json', 'outputs/calibration/calibration.lock.json', 'outputs/rules.json',
         'outputs/val_frozen.json', 'outputs/manifest.lock.json', 'outputs/manifest/runs.csv',
         'outputs/manifest/runs.json', 'outputs/test_opened.json', 'outputs/decisions.jsonl',
         'outputs/queue/runlist_s05.json'] + \
    ['outputs/%s/%s/%s' % (s, d, f) for s in C.REPLICA for d in ('report_val_frozen', 'report_test')
     for f in ('summary.md', 'onset_collapse.md', 'onset_collapse.csv', 'levels.csv', 'per_view.csv', 'trajectory.csv')] + \
    ['data/%s/%s' % (s, f) for s in C.REPLICA for f in ('split.json', 'views.json', 'split.lock.json', 'prepare.json',
                                                         'norm.json', 'levels.json', 'levels.lock.json')]


FINE_DECISION_TYPES = ('val_frozen_v2', 'manifest_v2_lock')     # s15a: entries appended by the fine round (plan revision V2)


def coarse_decisions_sha(p):
    """s15a: outputs/decisions.jsonl is append-only and the fine round (plan revision V2 §6) appends its own entries; this
    table lists the coarse state, so the sha256 is taken over the lines before the first fine-round entry (= the whole
    file as it was when Sections 1-10 were written). The full current file is listed in Section 11."""
    C._track(p)
    with open(p, 'rb') as f:
        lines = f.read().split(b'\n')
    keep = []
    for ln in lines:
        if ln.strip() and json.loads(ln).get('type') in FINE_DECISION_TYPES:
            break
        keep.append(ln)
    b = b'\n'.join(keep)
    if keep and keep[-1] != b'':
        b += b'\n'
    return hashlib.sha256(b).hexdigest()


def files_table(lang):
    h = HDR[lang]['files']
    lines = [h, C.sep(h)]
    for f in FILES:
        p = os.path.join(C.MIR['replica'], f)
        s = coarse_decisions_sha(p) if f == 'outputs/decisions.jsonl' else sha(p)
        lines.append('| `%s` | `%s…` |' % (f, s[:16]))
    return lines


# ------------------------------------------------------------------------------------------------- facts
def facts():
    """numbers used in the prose (key -> printed string); every one from a run/report/lock file"""
    F = {}
    per, man = run_facts()
    F['n_runs'] = '%d' % sum(per[s]['planned'] for s in per)
    F['n_ok'] = '%d' % sum(per[s]['ok'] for s in per)
    F['n_first'] = '%d' % sum(per[s]['first'] for s in per)
    F['n_fail'] = '%d' % sum(per[s]['fail'] for s in per)
    F['n_manifest_rows'] = '%d' % len(man['runs'])
    F['n_runs_scene'] = '%d' % per['room0']['planned']
    lr = {r[0]: r for r in lock_rows()}
    F['t_cal_lock'] = lr['outputs/calibration/calibration.lock.json'][2]
    F['t_val_frozen'] = lr['outputs/val_frozen.json'][2]
    F['t_manifest'] = lr['outputs/manifest.lock.json'][2]
    F['t_test_opened'] = lr['outputs/test_opened.json'][2]
    F['cal_sha12'] = lr['outputs/calibration/calibration.json'][1][:12]
    tc = C.jload(os.path.join(C.MIR['replica'], 'logs', 'data', 's06_test_checks.json'))
    F['n_test_copies'] = '%d' % [c for c in tc['checks'] if c['check'].startswith('T6')][0]['detail']['copies_ok']
    for sc in C.REPLICA:
        for arm in ('fixed', 'so3'):
            c, v, t, vs, _ = cal_values(sc, arm)
            F['%s_%s_val_psnr' % (sc, arm)] = C.f3(c['psnr_mean'])
            F['%s_%s_val_ssim' % (sc, arm)] = C.f4(c['m_bar'])
            F['%s_%s_q_min' % (sc, arm)] = C.f3(c['q_min'])
            F['%s_%s_w' % (sc, arm)] = C.f3(c['w'])
            F['%s_%s_val_psnr_min' % (sc, arm)] = C.f3(min(x['psnr'] for x in vs))
            F['%s_%s_val_psnr_max' % (sc, arm)] = C.f3(max(x['psnr'] for x in vs))
        for arm in ('fixed', 'so3'):
            F['%s_%s_unaligned_q_min' % (sc, arm)] = C.f3(C.cal_of(sc, arm, 'unaligned')['q_min'])
            F['%s_%s_unaligned_n_qloo0' % (sc, arm)] = '%d' % sum(1 for q in C.cal_of(sc, arm, 'unaligned')['q_loo'] if q == 0)
        F['%s_so3_minus_fixed_val_psnr' % sc] = C.f3(C.cal_of(sc, 'so3')['psnr_mean'] - C.cal_of(sc, 'fixed')['psnr_mean'])
        for kind in C.KINDS:
            r = C.rep(sc, 'val')['oc'][('fixed', kind, 'aligned')]
            b = C.b_of(r)
            if b['case'] == 'interpolated':
                F['%s_fixed_%s_b_val' % (sc, kind)] = C.g3(b['crossing'])
            r0 = C.rep(sc, 'val')['levels'][('fixed', kind, 'aligned')][0]
            F['%s_fixed_%s_smallest_dpsnr_val' % (sc, kind)] = C.f3(float(r0['delta_psnr']))
        for kind in C.GEOM:
            r = C.rep(sc, 'val')['oc'][('so3', kind, 'aligned')]
            F['%s_so3_%s_b_val' % (sc, kind)] = C.g3(C.b_of(r)['crossing'])
    return F


def tables(lang):
    T = {'runs': runs_table(lang), 'lock': lock_table(lang), 'cal': cal_table(lang), 'smallest': smallest_table(lang),
         'files': files_table(lang)}
    for sc in C.REPLICA:
        T['main_%s' % sc] = main_table(sc, lang)
        T['levels_%s' % sc] = levels_table(sc, lang)
    return T


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', default='en', choices=('en', 'zh'))
    a = ap.parse_args()
    for k, v in tables(a.lang).items():
        print('## %s' % k)
        print('\n'.join(v))
        print()
    print(json.dumps(facts(), indent=1, ensure_ascii=False))
