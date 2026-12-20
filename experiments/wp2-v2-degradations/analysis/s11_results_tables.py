"""WP2 v2 s11: the result-document tables and facts, generated from the mirrored run files (stdlib only).

  python3 scripts/s11_results_tables.py [--lang en|zh] [--json OUT]
prints every table (markdown) of docs/results.md (en) / refine-logs/EXPERIMENT_RESULTS.md (zh). The documents contain
these lines verbatim (results_check.py R2). Values: the REMOTE report tables (outputs/<scene>/report_val_frozen/ and
report_test/, made by the reviewed s04 code) are what is printed; results_check.py recomputes them independently with
s11_results_lib.py. Costs, run counts, times: run records (run_meta.json, status.json), manifest, progress.txt.
Written in s11 (2026-12-04).
"""
import csv
import datetime as dt
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s11_results_lib as L  # noqa: E402

SPLITS = ('val', 'test')
W = {  # cell vocabulary per language
    'en': {'mixed_in': ' · mixed %s', 'nobs': 'not observed', 'nobs_to': 'not observed up to %s', 'strong_only': '%s poor (strongest level only)',
           'first_exceeds': 'smallest level > 1 dB', 'no_cross': 'not exceeded (ℓ_tol %s)', 'interp': '%s (ℓ_tol %s)',
           'stable': 'stable', 'degraded': 'degraded', 'mixed': 'mixed', 'none': 'none', 'greater': 'greater',
           'smaller': 'smaller', 'yes': 'yes', 'no': 'no', 'aligned': 'aligned', 'unaligned': 'unaligned'},
    'zh': {'mixed_in': ' · 混合 %s', 'nobs': '未观察到', 'nobs_to': '到 %s 未观察到', 'strong_only': '%s poor（仅最强档）',
           'first_exceeds': '最小档已 > 1 dB', 'no_cross': '未超过（ℓ_tol %s）', 'interp': '%s（ℓ_tol %s）',
           'stable': '稳定', 'degraded': '下降', 'mixed': '混合', 'none': '无', 'greater': '大于',
           'smaller': '小于', 'yes': '是', 'no': '否', 'aligned': '对齐', 'unaligned': '不对齐'},
}
HDR = {
    'en': {
        'runs': '| step | planned | final ok | va | tool | excluded attempts |',
        'cal': '| scene | arm | q_min | w | c_poor | m_range | val clean SSIM | val clean PSNR (dB) | test clean SSIM | test clean PSNR (dB) |',
        'main': '| arm | κ | score | unit | levels (n) | (a) onset | measured at onset ends | (a) collapse | (b) PSNR −1 dB | (c) depth onset | densify stop |',
        'o15': '| scene | κ | smallest level | val q per repeat | val nD/n | val verdict | val ΔSSIM | val ΔPSNR (dB) | test nD/n | test verdict | test ΔPSNR (dB) |',
        'so3': '| κ | level | fixed (a) val | so3 (a) val | fixed ΔPSNR val | so3 ΔPSNR val | fixed (a) test | so3 (a) test | fixed ΔPSNR test | so3 ΔPSNR test | so3 ATE before → after (cm) |',
        'inter': '| cell | I_0 val | I_1 val | val | I_0 test | I_1 test | test |',
        'cost': '| host | arm | runs | train wall mean (s) | train wall median (s) | VRAM peak mean (MiB) | Gaussians mean |',
        'pair': '| scene | pairs | so3 − fixed train wall mean (s) | so3 − fixed VRAM peak mean (MiB) | so3 − fixed Gaussians mean |',
    },
    'zh': {
        'runs': '| 步骤 | 计划 | 最终成功 | va | tool | 排除的 attempt |',
        'cal': '| 场景 | arm | q_min | w | c_poor | m_range | val 干净 SSIM | val 干净 PSNR（dB） | test 干净 SSIM | test 干净 PSNR（dB） |',
        'main': '| arm | κ | 分数 | 单位 | 档位（n） | (a) onset | onset 两端的实测强度 | (a) collapse | (b) PSNR −1 dB | (c) 深度 onset | 加密停止原因 |',
        'o15': '| 场景 | κ | 最小档 | val 每次重复的 q | val nD/n | val 判定 | val ΔSSIM | val ΔPSNR（dB） | test nD/n | test 判定 | test ΔPSNR（dB） |',
        'so3': '| κ | 档位 | fixed (a) val | so3 (a) val | fixed ΔPSNR val | so3 ΔPSNR val | fixed (a) test | so3 (a) test | fixed ΔPSNR test | so3 ΔPSNR test | so3 ATE 优化前 → 后（cm） |',
        'inter': '| 格子 | I_0 val | I_1 val | val | I_0 test | I_1 test | test |',
        'cost': '| 主机 | arm | run 数 | 训练墙钟均值（s） | 训练墙钟中位数（s） | 显存峰值均值（MiB） | 高斯数均值 |',
        'pair': '| 场景 | 配对数 | so3 − fixed 训练墙钟均值（s） | so3 − fixed 显存峰值均值（MiB） | so3 − fixed 高斯数均值 |',
    },
}


def sep(h):
    return '|' + '---|' * (h.count('|') - 1)


def lv(x):
    return '%g' % float(x)


def f3(x):
    return '%.3f' % x


def f4(x):
    return '%.4f' % x


def sci(x):
    return '%.2e' % x


# ------------------------------------------------------------------------------------------- remote tables
def remote(scene, split):
    d = L.report_dir(scene, split)
    oc = {(r['arm'], r['kind'], r['score_type']): r for r in L.csv_rows(os.path.join(d, 'onset_collapse.csv'))}
    lvl = {}
    for r in L.csv_rows(os.path.join(d, 'levels.csv')):
        lvl.setdefault((r['arm'], r['kind'], r['score_type']), []).append(r)
    inter = L.csv_rows(os.path.join(d, 'interaction.csv')) if scene == 'fr1' else None
    traj = L.csv_rows(os.path.join(d, 'trajectory.csv'))
    return {'oc': oc, 'levels': lvl, 'inter': inter, 'traj': traj}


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


def rng(x):
    v = json.loads(x) if x not in ('', None) else None
    if not v:
        return None
    return '%.3g' % v[0] if '%.3g' % v[0] == '%.3g' % v[1] else '%.3g–%.3g' % (v[0], v[1])


def measured_cell(r):
    """plan §6.4: onset endpoints as measured-strength ranges (min–max over the repeats, 3 significant digits)"""
    a, b = rng(r['realized_S']), rng(r['realized_D'])
    if r['onset_case'] == 'interval':
        return '%s / %s' % (a, b)
    if r['onset_case'] == 'at_or_below_smallest':
        return '— / %s' % b
    return '—'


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


def depth_cell(text, lang):
    """remote depth_onset text -> compact cell"""
    t = text
    if t.startswith('onset in ('):
        a, b = t[len('onset in ('):-1].split(', ')
        return '(%s, %s]' % (lv(a), lv(b))
    if t.startswith('onset not above the smallest tested level'):
        return '≤ %s' % lv(t.split('level ')[1].split(' ')[0])
    if t.startswith('onset not observed'):
        return W[lang]['nobs_to'] % lv(t.split('strongest evaluable level ')[1].split(' ')[0].rstrip(';'))
    return t


def b_cell(r, lang):
    b = json.loads(r['psnr_b'])
    w = W[lang]
    if b['case'] == 'interpolated':
        return w['interp'] % ('%.3g' % b['crossing'], lv(b['l_tol']))
    if b['case'] == 'first_exceeds':
        return w['first_exceeds']
    if b['case'] in ('no_crossing', 'not_exceeded'):
        return w['no_cross'] % lv(b['l_tol'])
    return b['case']


def densify_stops():
    """stop code (A1, B1, ...) per (scene, kind) from outputs/<scene>/densify/densify_plan_<scene>_<kind>.json"""
    out = {}
    for sc in L.SCENES:
        for kind in L.KINDS:
            d = L.jload(os.path.join(L.OUT, sc, 'densify', 'densify_plan_%s_%s.json' % (sc, kind)))
            out[(sc, kind)] = d['plan']['stop'].split(':')[0]
    return out


def main_table(scene, split, lang, R=None):
    R = R or remote(scene, split)
    ds = densify_stops()
    lines = [HDR[lang]['main'], sep(HDR[lang]['main'])]
    for arm in ('fixed', 'so3'):
        for kind in (L.KINDS if arm == 'fixed' else L.GEOM):
            for st in (('aligned', 'unaligned') if kind in L.GEOM else ('aligned',)):
                r = R['oc'][(arm, kind, st)]
                lvls = [float(x[0]) for x in json.loads(r['votes'])]
                stop = ds.get((scene, kind), '—') if (arm == 'fixed' and st == 'aligned') else '—'
                lines.append('| %s | %s | %s | %s | %s–%s (%d) | %s | %s | %s | %s | %s | %s |' % (
                    arm, kind, W[lang][st], L.UNIT[kind] or '—', lv(lvls[0]), lv(lvls[-1]), len(lvls), onset_cell(r, lang),
                    measured_cell(r), collapse_cell(r, lang), b_cell(r, lang), depth_cell(r['depth_onset'], lang), stop))
    return lines


def lvl_rows(R, arm, kind, st='aligned'):
    return sorted(R['levels'][(arm, kind, st)], key=lambda r: float(r['level']))


def o15_table(lang):
    Rv = {s: remote(s, 'val') for s in L.SCENES}
    Rt = {s: remote(s, 'test') for s in L.SCENES}
    h = HDR[lang]['o15']
    lines = [h, sep(h)]
    for s in L.SCENES:
        for kind in L.KINDS:
            v = lvl_rows(Rv[s], 'fixed', kind)[0]
            t = lvl_rows(Rt[s], 'fixed', kind)[0]
            q = ', '.join(f3(x) for x in json.loads(v['q']))
            lines.append('| %s | %s | %s | %s | %s/%s | %s | %s | %s | %s/%s | %s | %s |' % (
                s, kind, lv(v['level']), q, v['nD'], v['n'], W[lang][v['verdict']], f4(float(v['delta_ssim'])),
                f3(float(v['delta_psnr'])), t['nD'], t['n'], W[lang][t['verdict']], f3(float(t['delta_psnr']))))
    return lines


def so3_table(scene, lang):
    Rv, Rt = remote(scene, 'val'), remote(scene, 'test')
    h = HDR[lang]['so3']
    lines = [h, sep(h)]
    tr = {r['run_id']: r for r in Rv['traj']}
    sv = L.jload(os.path.join(L.report_dir(scene, 'val'), 'scores_val.json'))['runs']
    assert all(int(tr[x]['attempt']) == sv[x]['attempt'] for x in sv if '_clean_' not in x), 'trajectory attempt != scores'
    for kind in L.GEOM:
        so = {float(r['level']): r for r in lvl_rows(Rv, 'so3', kind)}
        fx = {float(r['level']): r for r in lvl_rows(Rv, 'fixed', kind)}
        sot = {float(r['level']): r for r in lvl_rows(Rt, 'so3', kind)}
        fxt = {float(r['level']): r for r in lvl_rows(Rt, 'fixed', kind)}
        for l in sorted(so):
            ids = ['%s_%s_%s_k%d_so3' % (scene, kind, L.fmt_level_id(kind, l), k) for k in (0, 1)]
            b = statistics.fmean(float(tr[i]['ate_trans_cm_before']) for i in ids)
            a = statistics.fmean(float(tr[i]['ate_trans_cm_after']) for i in ids)
            lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s → %s |' % (
                kind, lv(l), W[lang][fx[l]['verdict']], W[lang][so[l]['verdict']], f3(float(fx[l]['delta_psnr'])),
                f3(float(so[l]['delta_psnr'])), W[lang][fxt[l]['verdict']], W[lang][sot[l]['verdict']],
                f3(float(fxt[l]['delta_psnr'])), f3(float(sot[l]['delta_psnr'])), f3(b), f3(a)))
    return lines


def inter_table(lang):
    v = {r['cell']: r for r in remote('fr1', 'val')['inter']}
    t = {r['cell']: r for r in remote('fr1', 'test')['inter']}
    h = HDR[lang]['inter']
    lines = [h, sep(h)]
    for cell in v:
        Iv, It = json.loads(v[cell]['I']), json.loads(t[cell]['I'])
        sv = W[lang][{'+': 'greater', '-': 'smaller'}[v[cell]['sign']]] if v[cell]['interaction'] == 'True' else W[lang]['none']
        stt = W[lang][{'+': 'greater', '-': 'smaller'}[t[cell]['sign']]] if t[cell]['interaction'] == 'True' else W[lang]['none']
        name = cell.replace('__', ' × ').replace('(lo)', ' lo').replace('(hi)', ' hi')
        lines.append('| %s | %s | %s | %s | %s | %s | %s |' % (name, sci(Iv['0']), sci(Iv['1']), sv, sci(It['0']),
                                                              sci(It['1']), stt))
    return lines


# ------------------------------------------------------------------------------------------- runs and cost
def run_facts():
    pl = L.planned_runs()
    excl = L.excluded()
    man = L.jload(os.path.join(L.OUT, 'manifest.lock.json'))
    mrow = {r['run_id']: r for r in man['runs']}
    rows, tot = [], {'planned': 0, 'ok': 0, 'va': 0, 'tool': 0}
    for st, ids in pl.items():
        hosts = {'va': 0, 'tool': 0}
        ok = 0
        for rid in ids:
            a = L.final_attempt(rid, excl)
            if a is not None and mrow[rid]['status'] == 'ok' and mrow[rid]['attempt'] == a:
                ok += 1
                hosts[mrow[rid]['host']] += 1
        n_ex = sum(1 for (r, _) in excl if r in ids)
        rows.append((st, len(ids), ok, hosts['va'], hosts['tool'], n_ex))
        for k, x in zip(('planned', 'ok', 'va', 'tool'), (len(ids), ok, hosts['va'], hosts['tool'])):
            tot[k] += x
    return rows, tot, man


def runs_table(lang):
    rows, tot, _ = run_facts()
    h = HDR[lang]['runs']
    lines = [h, sep(h)] + ['| %s | %d | %d | %d | %d | %d |' % r for r in rows]
    lines.append('| %s | %d | %d | %d | %d | %d |' % ('total' if lang == 'en' else '合计', tot['planned'], tot['ok'], tot['va'],
                                                      tot['tool'], sum(r[5] for r in rows)))
    return lines


def cal_table(lang):
    cal = L.calibration()
    h = HDR[lang]['cal']
    lines = [h, sep(h)]
    for s in L.SCENES:
        sc_t = L.jload(os.path.join(L.report_dir(s, 'test'), 'scores_test.json'))['runs']
        views = L.split_views(s, 'test')
        pv = L.per_view(s, 'test')
        for arm in ('fixed', 'so3'):
            c = cal['scenes'][s][arm]['aligned']['calibration']
            cm = [pv[('%s_clean_k%d_%s' % (s, k, arm), sc_t['%s_clean_k%d_%s' % (s, k, arm)]['attempt'])]['aligned']
                  for k in range(5)]
            ts = statistics.fmean(L.mean_metric(t, views, 'ssim', -1.0) for t in cm)
            tp = statistics.fmean(L.mean_metric(t, views, 'psnr', 0.0) for t in cm)
            lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                s, arm, f3(c['q_min']), f3(c['w']), f4(c['c_poor']), f4(c['m_range']), f4(c['m_bar']), f3(c['psnr_mean']),
                f4(ts), f3(tp)))
    return lines


def cost_rows():
    """main-role study runs (planned s06-s10 minus __xhost), final attempts: host, arm, train wall (status.json),
    VRAM peak and Gaussians (run_meta.json post)"""
    pl = L.planned_runs()
    excl = L.excluded()
    out = []
    for st, ids in pl.items():
        for rid in ids:
            a = L.final_attempt(rid, excl)
            m, s = L.run_record(rid, a)
            post = m.get('post') or {}
            out.append({'run_id': rid, 'step': st, 'host': m['host_key'], 'arm': m['spec']['arm'], 'role': m['spec']['role'],
                        'train_wall_s': s['train_wall_s'], 'vram': (post.get('vram') or {}).get('peak_MiB'),
                        'gauss': post.get('n_gaussians'), 'end': s['time']})
    return out


def cost_table(lang):
    rows = cost_rows()
    h = HDR[lang]['cost']
    lines = [h, sep(h)]
    for host in ('va', 'tool'):
        for arm in ('fixed', 'so3'):
            g = [r for r in rows if r['host'] == host and r['arm'] == arm]
            if not g:
                continue
            tw = [r['train_wall_s'] for r in g]
            lines.append('| %s | %s | %d | %.1f | %.1f | %.0f | %.0f |' % (
                host, arm, len(g), statistics.fmean(tw), statistics.median(tw), statistics.fmean(r['vram'] for r in g),
                statistics.fmean(r['gauss'] for r in g)))
    return lines


def pair_table(lang):
    rows = {r['run_id']: r for r in cost_rows()}
    h = HDR[lang]['pair']
    lines = [h, sep(h)]
    for s in L.SCENES:
        pr = [(rows[i.replace('_so3', '_fixed')], rows[i]) for i in rows if i.startswith(s + '_') and i.endswith('_so3')
              and '_clean_' not in i]
        assert all(f['host'] == 'va' and o['host'] == 'va' for f, o in pr)
        lines.append('| %s | %d | %.1f | %.0f | %.0f |' % (
            s, len(pr), statistics.fmean(o['train_wall_s'] - f['train_wall_s'] for f, o in pr),
            statistics.fmean(o['vram'] - f['vram'] for f, o in pr), statistics.fmean(o['gauss'] - f['gauss'] for f, o in pr)))
    return lines


def T(x):
    return dt.datetime.strptime(x, '%Y-%m-%dT%H:%M:%S%z')


CET = dt.timezone(dt.timedelta(hours=1))


def cet(x):
    return T(x).astimezone(CET)


def facts():
    """scalar facts quoted in the prose (name -> value); results_check.py accepts a prose number only if it is one of
    these (formatted), a table value or an allow-listed plan constant"""
    rows, tot, man = run_facts()
    to = L.jload(os.path.join(L.OUT, 'test_opened.json'))
    prog = open(L._track(os.path.join(L.OUT, 'campaign', 'progress.txt'))).read().splitlines()
    t0 = T(prog[0].split(' ')[0])
    t1 = T([x for x in prog if 'END campaign' in x][0].split(' ')[0])
    cr = cost_rows()
    tool = sorted((r for r in cr if r['host'] == 'tool'), key=lambda r: r['end'])
    excl = sorted(L.excluded())
    val_ties, test_ties = ties('val'), ties('test')
    tim = L.jload(os.path.join(L.MIR, 'docs', 'timing.json'))['projection']
    _lv1 = L.jload(os.path.join(L.MIR, 'data', 'fr1_desk', 'levels.json'))['kinds']['pose_rot']['levels']   # 0.439 -> 1.8
    f = {
        'n_planned': tot['planned'], 'n_ok': tot['ok'], 'n_va': tot['va'], 'n_tool': tot['tool'],
        'n_main': tot['planned'] - sum(1 for r in cr if r['role'] == 'xhost'), 'n_xhost': sum(1 for r in cr if r['role'] == 'xhost'),
        'n_manifest_rows': len(man['runs']), 'n_manifest_ok': sum(1 for r in man['runs'] if r['status'] == 'ok'),
        'n_excluded': len(excl),
        'campaign_start_cet': t0.astimezone(CET).strftime('%Y-%m-%d %H:%M'),
        'campaign_end_cet': t1.astimezone(CET).strftime('%Y-%m-%d %H:%M:%S'),
        'campaign_wall_h': round((t1 - t0).total_seconds() / 3600, 1),
        'timing_h_3slots': round(tim['idealized_h_3slots'], 1), 'timing_h_va_only': round(tim['idealized_h_va_only'], 1),
        'manifest_lock_cet': cet(man['created']).strftime('%Y-%m-%d %H:%M:%S'),
        'test_opened_cet': cet(to['time']).strftime('%Y-%m-%d %H:%M:%S'),
        'calibration_sha8': man['calibration_sha256'][:8], 'manifest_sha8': _sha(os.path.join(L.OUT, 'manifest.lock.json'))[:8],
        'val_frozen_sha8': man['val_frozen_sha256'][:8],
        'tool_last_used_end_cet': cet(tool[-1]['end']).strftime('%H:%M:%S'), 'tool_last_used_run': tool[-1]['run_id'],
        'val_ties': len(val_ties), 'test_ties': len(test_ties),
        'val_tie_flips': [t for t in val_ties if t[3]], 'test_tie_flips': [t for t in test_ties if t[3]],
        'n_smoke_timing': len(man['runs']) - tot['planned'],
        'n_so3_pairs': sum(1 for r in cr if r['arm'] == 'so3' and '_clean_' not in r['run_id']),
        'n_inter_cells': len(L.csv_rows(os.path.join(L.report_dir('fr1', 'val'), 'interaction.csv'))),
        'fr1_rot_coarse_ratio': round(_lv1[3] / _lv1[2]),
    }
    f['val_tie_flip_q'] = f['val_tie_flips'][0][2] if f['val_tie_flips'] else None
    return f


def _sha(p):
    import hashlib
    with open(L._track(p), 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def ties(split):
    """runs whose exact q equals the exact q_min (a tie of the rule q >= q_min); flag = the remote float class differs
    from the exact one -> [(run_id, score_type, 'num/den', remote class differs?)]"""
    sc = L.score(split)
    out = []
    for s in L.SCENES:
        rv = L.jload(os.path.join(L.report_dir(s, split), 'scores_%s.json' % split))['runs']
        for (rid, st), r in sc['runs'].items():
            if r['scene'] != s:
                continue
            qmin = min(L.val_qloo(s, r['arm'], st))
            if r['q'] == qmin:
                out.append((rid, st, '%d/%d' % (r['q'].numerator, r['q'].denominator),
                            rv[rid]['verdict'][st]['class'] != r['class']))
    return out


def all_tables(lang):
    t = {'runs': runs_table(lang), 'cal': cal_table(lang), 'o15': o15_table(lang), 'inter': inter_table(lang),
         'cost': cost_table(lang), 'pair': pair_table(lang)}
    for s in L.SCENES:
        for sp in SPLITS:
            t['main_%s_%s' % (s, sp)] = main_table(s, sp, lang)
        t['so3_%s' % s] = so3_table(s, lang)
    return t


if __name__ == '__main__':
    lang = sys.argv[sys.argv.index('--lang') + 1] if '--lang' in sys.argv else 'en'
    for name, lines in all_tables(lang).items():
        print('<!-- table %s -->' % name)
        print('\n'.join(lines))
        print()
    if '--facts' in sys.argv:
        print(json.dumps(facts(), indent=1, ensure_ascii=False, default=str))
