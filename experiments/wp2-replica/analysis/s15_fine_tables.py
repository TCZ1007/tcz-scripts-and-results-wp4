"""wp2-replica s15a: tables and facts of Section 11 "Fine round (plan revision V2)" of the result documents (stdlib only,
local, read-only).

  python3 scripts/s15_fine_tables.py [--lang en|zh]      prints every table (markdown) and the facts
  import: tables(lang) -> {name: [lines]}, facts() -> {key: str}
Values printed are the REMOTE merged-grid report tables (outputs/<scene>/report_{val,test}_v2/, written by the reviewed
s13_50_report_v2.py = s04_60_report.score_scene with the locked calibration and the coarse q_low), the coarse report tables
(Sections 4-5, s06_common readers), levels_v2.json, the control-gate record, the V2 freeze / lock / opening files, the
s13 V2 selftest record and the run records of the va mirror. results_check.py (R11) recomputes the merged-grid scoring
independently (s15_fine_lib.py) and every fact. Plan revision V2: refine-logs/EXPERIMENT_PLAN_V2.md. Written in s15a
(2026-12-07). Never reads sealed/.
"""
import argparse
import datetime as dt
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s06_common as C  # noqa: E402

MIR = C.MIR['replica']
OUT = os.path.join(MIR, 'outputs')
V2DIR = {'val': 'report_val_v2', 'test': 'report_test_v2'}
CET = dt.timezone(dt.timedelta(hours=1))
FIG_NUM = os.path.join(os.environ.get('S07_FIGDIR') or os.path.join(C.H, 'figures'), 'data', 'figure_numbers_fine.json')
PREFIX = {'en': 'figures/', 'zh': '../figures/'}
HDR = {
    'en': {
        'levels': '| κ | unit | coarse levels (fr3, Sections 4–5) | new levels (V2) | merged grid |',
        'runs': '| scene | fine runs planned | final ok | ok at attempt 1 | failures | control runs ok / planned |',
        'ctl': '| scene | control run | reference run | val PSNR control (dB) | val PSNR reference (dB) | ΔPSNR (dB) | PSNR tolerance (dB) | val SSIM control | val SSIM reference | ΔSSIM | SSIM tolerance | gate |',
        'lock': '| file | sha256 | time (CET) |',
        'main': '| κ | score | (a) onset coarse → merged | (a) collapse coarse → merged | (b) PSNR −1 dB coarse → merged | (c) depth onset coarse → merged |',
        'levels_fine': '| κ | new level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |',
        'exposure': '| scene | k | condition | training frames identical to clean | training frames |',
        'files': '| file | sha256 |',
    },
    'zh': {
        'levels': '| κ | 单位 | 粗档位（fr3，第 4–5 节） | 新档位（V2） | 合并网格 |',
        'runs': '| 场景 | 计划的细档 run | 最终成功 | 第 1 次尝试成功 | 失败 | 对照 run 成功 / 计划 |',
        'ctl': '| 场景 | 对照 run | 参照 run | val PSNR 对照（dB） | val PSNR 参照（dB） | ΔPSNR（dB） | PSNR 容差（dB） | val SSIM 对照 | val SSIM 参照 | ΔSSIM | SSIM 容差 | 门 |',
        'lock': '| 文件 | sha256 | 时间（CET） |',
        'main': '| κ | 分数 | (a) onset 粗 → 合并 | (a) collapse 粗 → 合并 | (b) PSNR −1 dB 粗 → 合并 | (c) 深度 onset 粗 → 合并 |',
        'levels_fine': '| κ | 新档位 | 实测 ℓ̂（最小–最大） | 辅助轴 px（派生量） | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR（dB）val ‖ test | (c) val ‖ test |',
        'exposure': '| 场景 | k | 条件 | 与干净帧相同的训练帧 | 训练帧 |',
        'files': '| 文件 | sha256 |',
    },
}
WORD = {'en': {'ok': 'ok', 'fail': 'not ok'}, 'zh': {'ok': '通过', 'fail': '未通过'}}


def o(*p):
    return os.path.join(OUT, *p)


def sha(p):
    C._track(p)
    return C.READ[os.path.relpath(p, C.ROOT)]


def cet(s):
    return dt.datetime.strptime(s, '%Y-%m-%dT%H:%M:%S%z').astimezone(CET).strftime('%Y-%m-%d %H:%M:%S')


# --------------------------------------------------------------------------------------------- readers
_VREP = {}


def vrep(scene, split):
    """merged-grid report tables of one scene/split (same structure as s06_common.rep)"""
    return C._cached(_VREP, (scene, split), lambda: _vrep_build(scene, split))


def _vrep_build(scene, split):
    d = os.path.join(OUT, scene, V2DIR[split])
    oc = {(r['arm'], r['kind'], r['score_type']): r for r in C.csv_rows(os.path.join(d, 'onset_collapse.csv'))}
    lv_ = {}
    for r in C.csv_rows(os.path.join(d, 'levels.csv')):
        lv_.setdefault((r['arm'], r['kind'], r['score_type']), []).append(r)
    for k in lv_:
        lv_[k].sort(key=lambda r: float(r['level']))
    return {'oc': oc, 'levels': lv_, 'scores': C.jload(os.path.join(d, 'scores_%s.json' % split))}


def levels_v2(scene):
    return C.jload(os.path.join(MIR, 'data', C.SCENE_DIR[scene], 'levels_v2.json'))


def new_levels(kind):
    a, b = (levels_v2(s)['kinds'][kind]['levels'] for s in C.REPLICA)
    if a != b:
        raise RuntimeError('levels_v2 differ between scenes for %s' % kind)
    return [float(x) for x in a]


def runlist(step):
    return [r['run_id'] for r in C.jload(o('queue', 'runlist_%s.json' % step))['runs']]


def manifest_v2():
    return C.jload(o('manifest_v2.lock.json'))


def attempts(scene, rid):
    d = os.path.join(OUT, scene, 'runs', rid)
    return sorted(int(a[1:]) for a in os.listdir(d) if a.startswith('a') and a[1:].isdigit())


def vaux_of(scene, split, kind, row):
    key = {'pose_rot': 'd_bar_px_all_train', 'pose_trans': 'd_bar_px_all_train',
           'blur': 'mean_blur_px_mean_over_frames'}.get(kind)
    if key is None:
        return None
    sv = vrep(scene, split)['scores']['runs']
    vals = []
    for rid in C.level_run_ids(scene, 'fixed', kind, row):
        m = C.run_meta(scene, rid, sv[rid]['attempt'])
        vals.append(float(m['pert_stats']['components'][kind][key]))
    return statistics.fmean(vals)


# --------------------------------------------------------------------------------------------- tables
def levels_table(lang):
    h = HDR[lang]['levels']
    lines = [h, C.sep(h)]
    for kind in C.KINDS:
        lj = levels_v2('room0')['kinds'][kind]
        lines.append('| %s | %s | %s | %s | %s |' % (
            kind, C.UNIT[kind], ', '.join(C.lv(x) for x in C.coarse_levels('room0', kind)),
            ', '.join(C.lv(x) for x in new_levels(kind)), ', '.join(C.lv(x) for x in lj['merged_grid'])))
    return lines


def run_facts():
    man = manifest_v2()
    mrow = {r['run_id']: r for r in man['runs']}
    fine, ctl = runlist('s14'), runlist('s14_ctl')
    per = {}
    for sc in C.REPLICA:
        ids = [r for r in fine if r.startswith(sc + '_')]
        cids = [r for r in ctl if r.startswith(sc + '_')]
        ok = [r for r in ids if mrow.get(r, {}).get('status') == 'ok']
        per[sc] = {'planned': len(ids), 'ok': len(ok), 'first': sum(1 for r in ok if attempts(sc, r) == [1] and
                                                                     mrow[r]['attempt'] == 1),
                   'fail': len(ids) - len(ok), 'ctl_ok': sum(1 for r in cids if mrow.get(r, {}).get('status') == 'ok'),
                   'ctl': len(cids)}
    return per, man


def runs_table(lang):
    per, _ = run_facts()
    h = HDR[lang]['runs']
    lines = [h, C.sep(h)]
    for sc in C.REPLICA:
        p = per[sc]
        lines.append('| %s | %d | %d | %d | %d | %d / %d |' % (sc, p['planned'], p['ok'], p['first'], p['fail'],
                                                               p['ctl_ok'], p['ctl']))
    t = {k: sum(per[s][k] for s in per) for k in per['room0']}
    lines.append('| %s | %d | %d | %d | %d | %d / %d |' % (C.W[lang]['total'], t['planned'], t['ok'], t['first'],
                                                           t['fail'], t['ctl_ok'], t['ctl']))
    return lines


def ctl_record():
    return C.jload(o('ctl_check_v2.json'))


def ctl_table(lang):
    d = ctl_record()
    h = HDR[lang]['ctl']
    lines = [h, C.sep(h)]
    for sc in C.REPLICA:
        s = d['scenes'][sc]
        lines.append('| %s | `%s` | `%s` | %s | %s | %+.3f | %s | %s | %s | %+.6f | %s | %s |' % (
            sc, s['control'], s['reference'], C.f3(s['psnr_ctl']), C.f3(s['psnr_ref']), s['d_psnr_db'],
            C.f3(s['tol_psnr_db']), C.f4(s['ssim_ctl']), C.f4(s['ssim_ref']), s['d_ssim'], C.f4(s['tol_ssim']),
            WORD[lang]['ok' if s['ok'] else 'fail']))
    return lines


def lock_rows():
    return [('outputs/ctl_check_v2.json', sha(o('ctl_check_v2.json')), cet(ctl_record()['time'])),
            ('outputs/val_frozen_v2.json', sha(o('val_frozen_v2.json')), cet(C.jload(o('val_frozen_v2.json'))['created'])),
            ('outputs/manifest_v2.lock.json', sha(o('manifest_v2.lock.json')), cet(manifest_v2()['created'])),
            ('outputs/test_opened_v2.json', sha(o('test_opened_v2.json')), cet(C.jload(o('test_opened_v2.json'))['time']))]


def lock_table(lang):
    h = HDR[lang]['lock']
    return [h, C.sep(h)] + ['| `%s` | `%s` | %s |' % r for r in lock_rows()]


def cells():
    for kind in C.KINDS:
        for st in (('aligned', 'unaligned') if kind in C.GEOM else ('aligned',)):
            yield kind, st


def arrow(a, b):
    return '%s → %s' % (a, b)


def main_table(scene, split, lang):
    """fixed arm; coarse cell (Sections 4.x) → merged-grid cell, one split"""
    h = HDR[lang]['main']
    lines = [h, C.sep(h)]
    rc, rm = C.rep(scene, split), vrep(scene, split)
    for kind, st in cells():
        a, b = rc['oc'][('fixed', kind, st)], rm['oc'][('fixed', kind, st)]
        lines.append('| %s | %s | %s | %s | %s | %s |' % (
            kind, C.W[lang][st], arrow(C.onset_cell(a, lang), C.onset_cell(b, lang)),
            arrow(C.collapse_cell(a, lang), C.collapse_cell(b, lang)), arrow(C.b_cell(a, lang), C.b_cell(b, lang)),
            arrow(C.depth_cell(a['depth_onset'], lang), C.depth_cell(b['depth_onset'], lang))))
    return lines


def fine_rows(scene, split, kind):
    return [r for r in vrep(scene, split)['levels'][('fixed', kind, 'aligned')] if r['coarse'] == 'False']


def levels_fine_table(scene, lang):
    """primary (aligned) score, the new levels only (fixed arm)"""
    h = HDR[lang]['levels_fine']
    lines = [h, C.sep(h)]
    for kind in C.KINDS:
        for a, b in zip(fine_rows(scene, 'val', kind), fine_rows(scene, 'test', kind)):
            assert a['level'] == b['level']
            aux = vaux_of(scene, 'val', kind, a)
            lines.append('| %s | %s | %s–%s | %s | %s/%s/%s %s | %s/%s/%s %s | %s | %s | %s |' % (
                kind, C.lv(a['level']), C.g3(float(a['realized_min'])), C.g3(float(a['realized_max'])),
                '—' if aux is None else C.g3(aux), a['nS'], a['nD'], a['nP'], C.W[lang][a['verdict']],
                b['nS'], b['nD'], b['nP'], C.W[lang][b['verdict']], C.f4(float(a['delta_ssim'])),
                C.vv(C.f3(float(a['delta_psnr'])), C.f3(float(b['delta_psnr']))),
                C.vv(C.W[lang][a['depth_verdict']], C.W[lang][b['depth_verdict']])))
    return lines


def selftest():
    return C.jload(os.path.join(MIR, 'logs', 'data', 's13_selftest_v2.json'))


def exposure_rows():
    lv0 = new_levels('exposure')[0]
    out = []
    for c in selftest()['conditions']:
        if c['kind'] == 'exposure' and float(c['level']) == lv0:
            m = re.search(r'_k(\d)$', c['cond'])
            out.append((c['scene'], int(m.group(1)), c['cond'].split('/')[-1], c['n_rgb_identical_to_clean'],
                        c['n_rgb_files']))
    out.sort(key=lambda x: (C.REPLICA.index(x[0]), x[1]))
    return out


def exposure_table(lang):
    h = HDR[lang]['exposure']
    return [h, C.sep(h)] + ['| %s | %d | `%s` | %d | %d |' % r for r in exposure_rows()]


FILES = ['outputs/ctl_check_v2.json', 'outputs/val_frozen_v2.json', 'outputs/manifest_v2.lock.json',
         'outputs/test_opened_v2.json', 'outputs/decisions.jsonl', 'outputs/queue/runlist_s14.json',
         'outputs/queue/runlist_s14_ctl.json'] + \
    ['data/%s/%s' % (s, f) for s in C.REPLICA for f in ('levels_v2.json', 'levels_v2.lock.json')] + \
    ['outputs/%s/%s/%s' % (s, d, f) for s in C.REPLICA for d in ('report_val_v2', 'report_test_v2')
     for f in ('summary.md', 'onset_collapse.md', 'onset_collapse.csv', 'levels.csv', 'per_view.csv', 'trajectory.csv')]


def files_table(lang):
    h = HDR[lang]['files']
    lines = [h, C.sep(h)]
    for f in FILES:
        lines.append('| `%s` | `%s…` |' % (f, sha(os.path.join(MIR, f))[:16]))
    return lines


# --------------------------------------------------------------------------------------------- figures (captions)
def fig_numbers():
    with open(FIG_NUM) as f:
        return json.load(f)


def caption_numbers(fn=None):
    """numbers printed in the Section 11 figure captions -> {key: value}; figure_asserts_fine.py recomputes each"""
    fn = fn or fig_numbers()
    out = {'n_figs': len(fn['files'])}
    for s in C.REPLICA:
        c = fn['curve']['fig_fine_curve_%s_val' % s]
        out['q_min/%s' % s] = c['q_min']
        out['qd_min/%s' % s] = c['qd_min']
        out['n_fine_pts/%s' % s] = sum(1 for k, v in c['panels'].items() if k.endswith('/a') for x in v
                                       if x['meta']['t'] == 'rep' and x['meta']['fine'])
        sc = fn['scores']['fig_fine_scores_%s_val' % s]
        out['n_cells/%s' % s] = len(sc['cells'])
        out['n_fine_cells/%s' % s] = sum(1 for x in sc['cells'] if x['fine'])
    return out


def fmt(x):
    return format(float(x), '.3g')


def link(lang, name):
    return '[%s](%s%s)' % (name, PREFIX[lang], name)


def figs_table(lang):
    if not os.path.exists(FIG_NUM):
        return ['(figures not built)']
    n = caption_numbers()
    L = []
    for s in C.REPLICA:
        nm = 'fig_fine_curve_%s_val.png' % s
        if lang == 'en':
            L.append('- %s — %s, validation, `fixed` arm, merged grid: rows = kinds, columns = (a) SSIM view retention q '
                     '(dashed line q_min = %s), (b) ΔPSNR with the 1 dB line and the interpolated crossing, (c) depth view '
                     'retention qd (dashed line qd_min = %s). One marker per repeat at its measured strength; the %s repeats '
                     'at the new levels have a black edge and a larger size, the coarse repeats are drawn as in Section 10. '
                     'Blur: exposure time on a nominal 30 Hz time base (assumption).'
                     % (link(lang, nm), s, fmt(n['q_min/%s' % s]), fmt(n['qd_min/%s' % s]), n['n_fine_pts/%s' % s]))
        else:
            L.append('- %s — %s，验证集，`fixed` 组，合并网格：行 = 种类，列 = (a) SSIM 视角保持率 q（虚线 q_min = %s）、(b) ΔPSNR '
                     '（1 dB 线与插值交点）、(c) 深度视角保持率 qd（虚线 qd_min = %s）。每次重复一个点，横坐标为实测强度；新档位的 %s '
                     '个重复点用黑边、较大的点，粗档位的点画法同第 10 节。blur：名义 30 Hz 时间基准上的曝光时间（假设）。'
                     % (link(lang, nm), s, fmt(n['q_min/%s' % s]), fmt(n['qd_min/%s' % s]), n['n_fine_pts/%s' % s]))
    for s in C.REPLICA:
        nm = 'fig_fine_scores_%s_val.png' % s
        if lang == 'en':
            L.append('- %s — %s, validation, `fixed` arm: (a) verdict per merged-grid level (%s cells, %s of them at new '
                     'levels, marked "V2" with a black corner triangle) with nS/nD/nP and the merged-grid onset interval and collapse '
                     'outlines. Blur: nominal 30 Hz time base (assumption).'
                     % (link(lang, nm), s, n['n_cells/%s' % s], n['n_fine_cells/%s' % s]))
        else:
            L.append('- %s — %s，验证集，`fixed` 组：合并网格每档的 (a) 判定（%s 格，其中 %s 格是新档位，标 "V2" 和左上角黑色三角），'
                     '附 nS/nD/nP 和合并网格上的 onset 区间与 collapse 框线。blur：名义 30 Hz 时间基准（假设）。'
                     % (link(lang, nm), s, n['n_cells/%s' % s], n['n_fine_cells/%s' % s]))
    return L


# --------------------------------------------------------------------------------------------- facts
def decided_date():
    t = open(os.path.join(C.H, 'refine-logs', 'DECISIONS.md'), encoding='utf-8').read()
    m = re.search(r'^## O16 · (\d{4}-\d\d-\d\d) ', t, re.M)
    return m.group(1)


def facts():
    F = {}
    per, man = run_facts()
    F['fine_decided'] = decided_date()
    # s16: date of decision O15 (retrospective acceptance of plan revision V1), printed in Section 8
    F['fine_o15_date'] = re.search(r'^## O15 · (\d{4}-\d\d-\d\d) ', open(os.path.join(C.H, 'refine-logs', 'DECISIONS.md'),
                                                                        encoding='utf-8').read(), re.M).group(1)
    F['fine_n_new_levels'] = '%d' % sum(len(new_levels(k)) for k in C.KINDS)
    F['fine_n_fine_runs'] = '%d' % sum(per[s]['planned'] for s in per)
    F['fine_n_ctl_runs'] = '%d' % sum(per[s]['ctl'] for s in per)
    F['fine_n_runs'] = '%d' % (len(runlist('s14')) + len(runlist('s14_ctl')))
    F['fine_n_ok'] = '%d' % sum(1 for r in man['runs'] if r['status'] == 'ok')
    F['fine_n_first'] = '%d' % (sum(per[s]['first'] for s in per) +
                                sum(1 for r in runlist('s14_ctl') if attempts(r.split('_', 1)[0], r) == [1]))
    F['fine_n_fail'] = '%d' % sum(1 for r in man['runs'] if r['status'] != 'ok')
    lr = {r[0]: r for r in lock_rows()}
    F['fine_t_ctl'] = lr['outputs/ctl_check_v2.json'][2]
    F['fine_t_val_frozen'] = lr['outputs/val_frozen_v2.json'][2]
    F['fine_t_manifest'] = lr['outputs/manifest_v2.lock.json'][2]
    F['fine_t_test_opened'] = lr['outputs/test_opened_v2.json'][2]
    F['fine_scan_findings'] = '%d' % man['scan']['findings']
    F['fine_n_test_copies'] = '%d' % len([f for f in os.listdir(o('test_opened_v2')) if f.endswith('.json')])
    F['fine_n_scored_scene'] = '%d' % len(vrep('room0', 'val')['scores']['runs'])
    ex = exposure_rows()
    F['fine_exp_level'] = C.lv(new_levels('exposure')[0])
    F['fine_exp_ident_min'] = '%d' % min(x[3] for x in ex)
    F['fine_exp_ident_max'] = '%d' % max(x[3] for x in ex)
    F['fine_exp_n_train'] = '%d' % ex[0][4]
    F['fine_exp_n_cond'] = '%d' % len(ex)
    vc = open(C._track(os.path.join(MIR, 'scripts', 'v2_common.py')), encoding='utf-8').read()
    F['fine_ctl_psnr_tol_min'] = '%g' % float(re.search(r'^CTL_V2_PSNR_TOL_MIN_DB = ([0-9.]+)', vc, re.M).group(1))
    F['fine_ctl_ssim_tol_min'] = '%g' % float(re.search(r'^CTL_V2_SSIM_TOL_MIN = ([0-9.]+)', vc, re.M).group(1))
    return F


def tables(lang):
    T = {'fine_levels': levels_table(lang), 'fine_runs': runs_table(lang), 'fine_ctl': ctl_table(lang),
         'fine_lock': lock_table(lang), 'fine_exposure': exposure_table(lang), 'fine_files': files_table(lang),
         'fine_figs': figs_table(lang)}
    for sc in C.REPLICA:
        for split in ('val', 'test'):
            T['fine_main_%s_%s' % (sc, split)] = main_table(sc, split, lang)
        T['fine_levels_%s' % sc] = levels_fine_table(sc, lang)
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
