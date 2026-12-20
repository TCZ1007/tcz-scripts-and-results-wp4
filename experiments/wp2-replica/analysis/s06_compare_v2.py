"""wp2-replica s06: side-by-side tables T1–T6 of Replica (room0, office0) and WP2 v2 (TUM fr3, fr1) — plan §12.

  python3 scripts/s06_compare_v2.py [--lang en|zh] [--json OUT]
  import: tables(lang) -> {'T1': [lines], ...}, sources() -> {path: sha256}, facts() -> {key: str}
Describes only: no statistics, no ranking, no attribution. Replica numbers come from the Replica report tables (s04
code, va mirror), v2 numbers from the v2 report tables of the v2 va mirror (WP2 v2 s11 outputs, audited in v2 s13; the
mirror equals va byte for byte, refine-logs/s06_v2_sources.sha256). Every table ends with the v2 files it used (sha256)
and the list of ways Replica and TUM differ at the same time (plan §1, §12). Same-level rows (T2) use fr3's coarse
levels (= Replica's levels, plan §4.2); fr1 is listed with its own coarse levels (no interpolation). v2 level rows can
hold more than 2 repeats (v2 densify round); their counts are printed. Written in s06 (2026-12-06). Never reads sealed/.
"""
import argparse
import json
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s06_common as C  # noqa: E402

SC4 = ('room0', 'office0', 'fr3', 'fr1')
SPLITS = ('val', 'test')
DIFF = {
    'en': 'Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; '
          'camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG '
          'source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time '
          'stamps. A difference between the columns is not attributed to any single one of these.',
    'zh': 'Replica 与 TUM 同时在这些方面不同：合成渲染 vs 真实 Kinect 采集；场景内容；相机轨迹；分辨率 1200×680 vs 640×480；'
          '训练帧 150 vs 186（fr3）/ 215（fr1）；源图像 JPEG vs PNG；渲染真值深度 vs Kinect 深度；名义 30 Hz 时间基准（假设）'
          'vs 真实时间戳。列之间的差别不归因到其中任何单一方面。',
}
HDR = {
    'en': {
        'T1': '| scene | arm | val PSNR (dB) mean (min–max) | val SSIM mean (min–max) | val LPIPS mean (min–max) | test PSNR (dB) mean | q_min | w | c_poor |',
        'T2': '| κ | level | room0 ΔPSNR (dB) | room0 ΔSSIM | room0 (a) | room0 (c) | office0 ΔPSNR (dB) | office0 ΔSSIM | office0 (a) | office0 (c) | fr3 ΔPSNR (dB) | fr3 ΔSSIM | fr3 (a) | fr3 (c) |',
        'T2fr1': '| κ | fr1 level | ΔPSNR (dB) | ΔSSIM | (a) | (c) |',
        'T3': '| scene | κ | arm | ℓ_tol val ‖ test | 1 dB crossing val ‖ test | aux. axis at the val crossing, px (derived) |',
        'T4': '| scene | κ | arm | (a) onset val ‖ test | (a) collapse val ‖ test | val votes per level (nS/nD/nP) |',
        'T5a': '| scene | so3 clean input ATE (cm, °) max | so3 clean ATE after (cm) mean (min–max) | so3 clean ATE after (°) mean (min–max) | so3 − fixed clean PSNR (dB) val ‖ test | so3 − fixed clean SSIM val ‖ test |',
        'T5b': '| scene | κ | level | fixed ΔPSNR (dB) val ‖ test | so3 ΔPSNR (dB) val ‖ test | so3 − fixed ΔPSNR (dB) val ‖ test | so3 ATE before → after (cm) | so3 ATE before → after (°) |',
        'T6': '| scene | arm | κ | (c) onset val ‖ test | (c) vs (a) val ‖ test | (c) vs (b) val ‖ test | depth coverage clean → strongest level (val) |',
    },
    'zh': {
        'T1': '| 场景 | arm | val PSNR（dB）均值（最小–最大） | val SSIM 均值（最小–最大） | val LPIPS 均值（最小–最大） | test PSNR（dB）均值 | q_min | w | c_poor |',
        'T2': '| κ | 档位 | room0 ΔPSNR（dB） | room0 ΔSSIM | room0 (a) | room0 (c) | office0 ΔPSNR（dB） | office0 ΔSSIM | office0 (a) | office0 (c) | fr3 ΔPSNR（dB） | fr3 ΔSSIM | fr3 (a) | fr3 (c) |',
        'T2fr1': '| κ | fr1 档位 | ΔPSNR（dB） | ΔSSIM | (a) | (c) |',
        'T3': '| 场景 | κ | arm | ℓ_tol val ‖ test | 1 dB 交点 val ‖ test | val 交点处的辅助轴 px（派生量） |',
        'T4': '| 场景 | κ | arm | (a) onset val ‖ test | (a) collapse val ‖ test | val 每档票数（nS/nD/nP） |',
        'T5a': '| 场景 | so3 干净输入 ATE（cm、°）最大值 | so3 干净 ATE 优化后（cm）均值（最小–最大） | so3 干净 ATE 优化后（°）均值（最小–最大） | so3 − fixed 干净 PSNR（dB）val ‖ test | so3 − fixed 干净 SSIM val ‖ test |',
        'T5b': '| 场景 | κ | 档位 | fixed ΔPSNR（dB）val ‖ test | so3 ΔPSNR（dB）val ‖ test | so3 − fixed ΔPSNR（dB）val ‖ test | so3 ATE 优化前 → 后（cm） | so3 ATE 优化前 → 后（°） |',
        'T6': '| 场景 | arm | κ | (c) onset val ‖ test | (c) 相对 (a) val ‖ test | (c) 相对 (b) val ‖ test | 深度覆盖率 干净 → 最强档（val） |',
    },
}
NOTE = {
    'en': {'v2src': 'v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in '
                    '`refine-logs/s06_v2_sources.sha256`): ', 'rsrc': 'Replica: the s06 report tables listed in Section 9.',
           'blur': 'Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.',
           'n': 'v2 level rows may contain more than 2 repeats (densify round): the counts nS/nD/nP show n.',
           'Q': 'ΔPSNR, ΔSSIM = clean mean − perturbed mean of the same arm and split (positive = loss); (a) = verdict nS/nD/nP; (c) = depth verdict; primary (aligned) score.'},
    'zh': {'v2src': 'v2 源文件（WP2 v2 va 工作区，只读；sha256 前缀，完整值见 `refine-logs/s06_v2_sources.sha256`）：', 'rsrc': 'Replica：第 9 节列出的 s06 报告表。',
           'blur': 'blur 档位是名义 30 Hz 时间基准上的曝光时间（这是假设：Replica 没有时间戳，计划 §4.3）；fr3/fr1 用真实时间戳。',
           'n': 'v2 的档位行可能有超过 2 次重复（加密轮）：票数 nS/nD/nP 显示 n。',
           'Q': 'ΔPSNR、ΔSSIM = 同一 arm、同一划分的干净均值 − 扰动均值（正值 = 损失）；(a) = 判定 nS/nD/nP；(c) = 深度判定；主分数（对齐）。'},
}
USED = {}                                     # table -> set of v2 paths read for it


def _mark(t, before=None):
    """v2 files read (or served from cache) while table t was built"""
    USED[t] = {p for p in C.CUR if 'wp2-v2-degradations' in p}


def footer(t, lang, blur=False, n=False, q=False):
    out = ['']
    if q:
        out.append('%s' % NOTE[lang]['Q'])
    if blur:
        out.append('%s' % NOTE[lang]['blur'])
    if n:
        out.append('%s' % NOTE[lang]['n'])
    out.append('%s %s' % (NOTE[lang]['rsrc'], NOTE[lang]['v2src'] + C.sha_list(USED.get(t, ()), lang)))
    out.append(DIFF[lang])
    return out


def arms_kinds():
    for arm in ('fixed', 'so3'):
        for kind in (C.KINDS if arm == 'fixed' else C.GEOM):
            yield arm, kind


def mmr(xs, f):
    return '%s (%s–%s)' % (f(statistics.fmean(xs)), f(min(xs)), f(max(xs)))


# ------------------------------------------------------------------------------------------------- T1
def T1(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T1']
    L = [h, C.sep(h)]
    for sc in SC4:
        for arm in ('fixed', 'so3'):
            v = C.clean_metrics(sc, arm, 'val')
            t = C.clean_metrics(sc, arm, 'test')
            c = C.cal_of(sc, arm)
            L.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                sc, arm, mmr([x['psnr'] for x in v], C.f3), mmr([x['ssim'] for x in v], C.f4),
                mmr([x['lpips'] for x in v], C.f4), C.f3(statistics.fmean(x['psnr'] for x in t)), C.f3(c['q_min']),
                C.f3(c['w']), C.f4(c['c_poor'])))
    _mark('T1', before)
    return L + footer('T1', lang)


# ------------------------------------------------------------------------------------------------- T2
def lvrow(sc, split, arm, kind, level):
    for r in C.rep(sc, split)['levels'][(arm, kind, 'aligned')]:
        if float(r['level']) == float(level):
            return r
    return None


def t2cells(sc, kind, level, lang):
    a, b = lvrow(sc, 'val', 'fixed', kind, level), lvrow(sc, 'test', 'fixed', kind, level)
    if a is None:
        return ['—'] * 4
    return [C.vv(C.f3(float(a['delta_psnr'])), C.f3(float(b['delta_psnr']))),
            C.vv(C.f4(float(a['delta_ssim'])), C.f4(float(b['delta_ssim']))),
            C.vv(C.verdict_cell(a, lang), C.verdict_cell(b, lang)),
            C.vv(C.W[lang][a['depth_verdict']], C.W[lang][b['depth_verdict']])]


def T2(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T2']
    L = [h, C.sep(h)]
    for kind in C.KINDS:
        lv3 = C.coarse_levels('fr3', kind)
        assert all(C.coarse_levels(s, kind) == lv3 for s in C.REPLICA), 'Replica levels != fr3 levels'
        for level in lv3:
            row = [kind, C.lv(level)]
            for sc in ('room0', 'office0', 'fr3'):
                row += t2cells(sc, kind, level, lang)
            L.append('| %s |' % ' | '.join(row))
    _mark('T2', before)
    L += footer('T2', lang, blur=True, n=True, q=True)
    C.CUR.clear()
    before = None
    h = HDR[lang]['T2fr1']
    L += ['', h, C.sep(h)]
    for kind in C.KINDS:
        for level in C.coarse_levels('fr1', kind):
            L.append('| %s |' % ' | '.join([kind, C.lv(level)] + t2cells('fr1', kind, level, lang)))
    _mark('T2fr1', before)
    return L + footer('T2fr1', lang, blur=True, n=True, q=True)


# ------------------------------------------------------------------------------------------------- T3
def aux_at_crossing(sc, arm, kind):
    """val: the derived aux axis (d̄ or blur px) log-interpolated with the same weight t as the 1 dB crossing between
    the bracketing levels (plan §6.6 interpolation on measured strength) -> float or None"""
    r = C.rep(sc, 'val')['oc'][(arm, kind, 'aligned')]
    b = C.b_of(r)
    if b['case'] != 'interpolated' or kind == 'exposure':
        return None
    rows = C.rep(sc, 'val')['levels'][(arm, kind, 'aligned')]
    j = [i for i, x in enumerate(rows) if float(x['level']) == float(b['l_tol'])][0]
    lo, hi = rows[j], rows[j + 1]
    ra = statistics.fmean(json.loads(lo['realized']))
    rb = statistics.fmean(json.loads(hi['realized']))
    t = (math.log(b['crossing']) - math.log(ra)) / (math.log(rb) - math.log(ra))
    xa, xb = C.aux_of(sc, 'val', arm, kind, lo), C.aux_of(sc, 'val', arm, kind, hi)
    return math.exp(math.log(xa) + t * (math.log(xb) - math.log(xa)))


def ltol(r, lang):
    b = C.b_of(r)
    if b['case'] == 'first_exceeds':
        return C.W[lang]['first_exceeds']
    return C.lv(b['l_tol']) if b.get('l_tol') is not None else '—'


def cross(r, lang):
    b = C.b_of(r)
    if b['case'] == 'interpolated':
        return C.g3(b['crossing'])
    if b['case'] == 'first_exceeds':
        return C.W[lang]['first_exceeds']
    return C.W[lang]['nobs']


def T3(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T3']
    L = [h, C.sep(h)]
    for sc in SC4:
        for arm, kind in arms_kinds():
            a, b = C.rep(sc, 'val')['oc'][(arm, kind, 'aligned')], C.rep(sc, 'test')['oc'][(arm, kind, 'aligned')]
            ax = aux_at_crossing(sc, arm, kind)
            L.append('| %s | %s | %s | %s | %s | %s |' % (
                sc, kind, arm, C.vv(ltol(a, lang), ltol(b, lang)), C.vv(cross(a, lang), cross(b, lang)),
                '—' if ax is None else C.g3(ax)))
    _mark('T3', before)
    return L + footer('T3', lang, blur=True)


# ------------------------------------------------------------------------------------------------- T4
def votes_cell(r):
    return '; '.join('%s: %d/%d/%d' % (C.lv(v[0]), v[1], v[2], v[3]) for v in json.loads(r['votes']))


def T4(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T4']
    L = [h, C.sep(h)]
    for sc in SC4:
        for arm, kind in arms_kinds():
            a, b = C.rep(sc, 'val')['oc'][(arm, kind, 'aligned')], C.rep(sc, 'test')['oc'][(arm, kind, 'aligned')]
            L.append('| %s | %s | %s | %s | %s | %s |' % (
                sc, kind, arm, C.vv(C.onset_cell(a, lang), C.onset_cell(b, lang)),
                C.vv(C.collapse_cell(a, lang), C.collapse_cell(b, lang)), votes_cell(a)))
    _mark('T4', before)
    return L + footer('T4', lang, blur=True, n=True)


# ------------------------------------------------------------------------------------------------- T5
def traj_mean(sc, rids, key):
    tr = C.rep(sc, 'val')['traj']
    return statistics.fmean(float(tr[r][key]) for r in rids)


def T5(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T5a']
    L = [h, C.sep(h)]
    for sc in SC4:
        tr = C.rep(sc, 'val')['traj']
        ids = C.clean_ids(sc, 'so3')
        tc = [float(tr[r]['ate_trans_cm_after']) for r in ids]
        rc = [float(tr[r]['ate_rot_deg_after']) for r in ids]
        dp, ds = [], []
        for split in SPLITS:
            s3 = C.clean_metrics(sc, 'so3', split)
            fx = C.clean_metrics(sc, 'fixed', split)
            dp.append(C.f3(statistics.fmean(x['psnr'] for x in s3) - statistics.fmean(x['psnr'] for x in fx)))
            ds.append(C.f4(statistics.fmean(x['ssim'] for x in s3) - statistics.fmean(x['ssim'] for x in fx)))
        inp = (max(float(tr[r]['ate_trans_cm_before']) for r in ids), max(float(tr[r]['ate_rot_deg_before']) for r in ids))
        L.append('| %s | %s, %s | %s | %s | %s | %s |' % (sc, C.f3(inp[0]), C.f3(inp[1]), mmr(tc, C.f3), mmr(rc, C.f3),
                                                        C.vv(*dp), C.vv(*ds)))
    _mark('T5a', before)                     # s08 (audit A11): T5a gets its own source note + difference list
    L += footer('T5a', lang)
    h = HDR[lang]['T5b']
    L += ['', h, C.sep(h)]
    for sc in SC4:
        for kind in C.GEOM:
            for level in C.coarse_levels(sc, kind):
                fv, ft = lvrow(sc, 'val', 'fixed', kind, level), lvrow(sc, 'test', 'fixed', kind, level)
                sv, st = lvrow(sc, 'val', 'so3', kind, level), lvrow(sc, 'test', 'so3', kind, level)
                if sv is None:
                    continue
                ids = C.level_run_ids(sc, 'so3', kind, sv)
                d = [float(sv['delta_psnr']) - float(fv['delta_psnr']), float(st['delta_psnr']) - float(ft['delta_psnr'])]
                L.append('| %s | %s | %s | %s | %s | %s | %s → %s | %s → %s |' % (
                    sc, kind, C.lv(level), C.vv(C.f3(float(fv['delta_psnr'])), C.f3(float(ft['delta_psnr']))),
                    C.vv(C.f3(float(sv['delta_psnr'])), C.f3(float(st['delta_psnr']))), C.vv(C.f3(d[0]), C.f3(d[1])),
                    C.f3(traj_mean(sc, ids, 'ate_trans_cm_before')), C.f3(traj_mean(sc, ids, 'ate_trans_cm_after')),
                    C.f3(traj_mean(sc, ids, 'ate_rot_deg_before')), C.f3(traj_mean(sc, ids, 'ate_rot_deg_after'))))
    _mark('T5', before)
    L += ['', {'en': 'so3 − fixed ΔPSNR is computed before rounding (it can differ by 0.001 from the difference of the two '
                     'printed values).',
               'zh': 'so3 − fixed ΔPSNR 在取整之前计算（与两个印出值之差可能相差 0.001）。'}[lang]]
    return L + footer('T5', lang, n=True)


# ------------------------------------------------------------------------------------------------- T6
def first_deg(r):
    """(a) first reproducibly degraded level or None"""
    return float(r['l_D']) if r['onset_case'] in ('interval', 'at_or_below_smallest') else None


def pos_a(r, lang):
    case, cS, cD = C.depth_parse(r['depth_onset'])
    aD = first_deg(r)
    if cD is None:
        return C.W[lang]['c_nobs']
    if aD is None:
        return C.W[lang]['a_nobs']
    return C.W[lang]['lower' if cD < aD else 'same' if cD == aD else 'higher']


def pos_b(r, lang):
    case, cS, cD = C.depth_parse(r['depth_onset'])
    b = C.b_of(r)
    if cD is None:
        return C.W[lang]['c_nobs']
    if b['case'] == 'first_exceeds':
        return C.W[lang]['b_first']
    if b['case'] != 'interpolated':
        return C.W[lang]['b_none']
    x = b['crossing']
    if cD < x:
        return C.W[lang]['lower']
    if (cS or 0.0) >= x:
        return C.W[lang]['higher']
    return C.W[lang]['brackets']


def T6(lang):
    C.CUR.clear()
    before = None
    h = HDR[lang]['T6']
    L = [h, C.sep(h)]
    for sc in SC4:
        for arm, kind in arms_kinds():
            a, b = C.rep(sc, 'val')['oc'][(arm, kind, 'aligned')], C.rep(sc, 'test')['oc'][(arm, kind, 'aligned')]
            top = C.rep(sc, 'val')['levels'][(arm, kind, 'aligned')][-1]
            cov_clean = statistics.fmean(x['cov'] for x in C.clean_metrics(sc, arm, 'val'))
            cov_top = statistics.fmean(C.run_cov(sc, 'val', r) for r in C.level_run_ids(sc, arm, kind, top))
            L.append('| %s | %s | %s | %s | %s | %s | %s → %s |' % (
                sc, arm, kind, C.vv(C.depth_cell(a['depth_onset'], lang), C.depth_cell(b['depth_onset'], lang)),
                C.vv(pos_a(a, lang), pos_a(b, lang)), C.vv(pos_b(a, lang), pos_b(b, lang)), C.f4(cov_clean),
                C.f4(cov_top)))
    _mark('T6', before)
    return L + footer('T6', lang, blur=True)


def tables(lang):
    return {'T1': T1(lang), 'T2': T2(lang), 'T3': T3(lang), 'T4': T4(lang), 'T5': T5(lang), 'T6': T6(lang)}


def sources():
    tables('en')
    return {p: s for p, s in sorted(C.READ.items()) if 'wp2-v2-degradations' in p}


def facts():
    """prose numbers taken from the T tables' sources (key -> printed string, same format as the tables)"""
    tables('en')
    F = {}
    for sc in SC4:
        tr = C.rep(sc, 'val')['traj']
        F['%s_so3_clean_ate_cm' % sc] = C.f3(statistics.fmean(float(tr[r]['ate_trans_cm_after']) for r in C.clean_ids(sc, 'so3')))
        F['%s_so3_minus_fixed_clean_psnr_val' % sc] = C.f3(
            statistics.fmean(x['psnr'] for x in C.clean_metrics(sc, 'so3', 'val')) -
            statistics.fmean(x['psnr'] for x in C.clean_metrics(sc, 'fixed', 'val')))
        for arm in ('fixed', 'so3'):
            F['%s_%s_val_psnr' % (sc, arm)] = C.f3(statistics.fmean(x['psnr'] for x in C.clean_metrics(sc, arm, 'val')))
        for arm, kind in arms_kinds():
            r = C.rep(sc, 'val')['oc'][(arm, kind, 'aligned')]
            b = C.b_of(r)
            if b['case'] == 'interpolated':
                F['%s_%s_%s_b_val' % (sc, arm, kind)] = C.g3(b['crossing'])
            if b.get('l_tol') is not None:
                F['%s_%s_%s_ltol_val' % (sc, arm, kind)] = C.lv(b['l_tol'])
            r0 = C.rep(sc, 'val')['levels'][(arm, kind, 'aligned')][0]
            F['%s_%s_%s_l0_dpsnr_val' % (sc, arm, kind)] = C.f3(float(r0['delta_psnr']))
    return F


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', default='en', choices=('en', 'zh'))
    ap.add_argument('--json')
    a = ap.parse_args()
    T = tables(a.lang)
    for k, v in T.items():
        print('## %s' % k)
        print('\n'.join(v))
        print()
    if a.json:
        with open(a.json, 'w') as f:
            json.dump({'tables': T, 'v2_sources': sources(), 'facts': facts()}, f, indent=1, ensure_ascii=False)
