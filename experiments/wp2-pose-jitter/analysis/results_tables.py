"""Generate every WP2 result table (s08) from the run files ONLY, mirrored under wp2-pose-jitter/remote-mirror/:
  logs/train/<run>/summary.json (43 runs; grouped and reduced by wp2_results_lib, not by 81's `groups`),
  logs/train/E0/e0_vs_b0.json, logs/train/init_pairs.json, logs/train/<run>/fixed_views.json,
  logs/train/queue_walltimes.json.
Stdlib only, deterministic. Used to write docs/results.md (EN) and refine-logs/EXPERIMENT_RESULTS.md (ZH); re-run by
results_check.py (R2), which requires every generated line to appear verbatim in both documents.
Rounding: values are printed with a fixed number of decimals per column (Python '{:,.Nf}', round-half-even on the
binary value); differences are computed from unrounded values; '−' is U+2212.
Usage (from wp2-pose-jitter/): python3 scripts/results_tables.py
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp2_results_lib as L  # noqa: E402

TR = L.TR
UNIT = {'rot': '°', 'trn': ' cm'}


def f(x, nd, sign=False):
    s = ('{:+,.%df}' if sign else '{:,.%df}') % nd
    return s.format(x).replace('-', '−')


def lv(fam, l):
    return '%g%s' % (l, UNIT[fam])


def mm(a, nd, sign=False):
    return '%s–%s' % (f(a['min'], nd, sign), f(a['max'], nd, sign))


def run_order(r):
    names = [n for n in r['runs'] if n != 'E0']
    return ['E0'] + sorted(names, key=lambda n: (L.parse(n)[1], L.parse(n)[0], L.parse(n)[2], L.parse(n)[4]))


def tables(R=None):
    R = R or L.compute()
    rows, G, FAM = R['rows'], R['groups'], R['family']
    t = {}
    # ---------------------------------------------------------------- F1 E0 vs B0
    E = json.load(open(os.path.join(TR, 'E0', 'e0_vs_b0.json')))
    lines = ['| metric (test views) | E0 | B0 | E0 − B0 | tolerance \\|E0 − B0\\| | pass |', '|---|---|---|---|---|---|']
    for lab, k, nd in (('PSNR (dB)', 'PSNR_dB', 3), ('SSIM', 'SSIM', 4), ('LPIPS-VGG', 'LPIPS_VGG', 4),
                       ('depth L1 (m)', 'depth_L1_m', 4), ('valid depth fraction, mean', 'valid_depth_ratio_mean', 4)):
        g = E['gated'][k]
        lines.append('| %s | %s | %s | %s | %g | %s |' % (lab, f(g['E0'], nd), f(g['B0'], nd), f(g['diff_E0_minus_B0'], nd, True),
                                                          g['tol_abs'], 'yes' if g['pass'] else 'NO'))
    t['e0_gated'] = lines
    lines = ['| record only | E0 | B0 | E0 − B0 |', '|---|---|---|---|']
    for lab, k, nd in (('depth AbsRel', 'depth_AbsRel', 4), ('depth RMSE (m)', 'depth_RMSE_m', 4), ('depth δ<1.25', 'depth_delta125', 4),
                       ('final Gaussians', 'gaussians_final_ckpt', 0), ('training wall time (s)', 'train_wall_s', 1),
                       ('peak memory, training, nvidia-smi (MiB)', 'vram_peak_nvidia_smi_train_MiB', 0)):
        g = E['record_only'][k]
        lines.append('| %s | %s | %s | %s |' % (lab, f(g['E0'], nd), f(g['B0'], nd), f(g['diff_E0_minus_B0'], nd, True)))
    t['e0_record'] = lines
    # ---------------------------------------------------------------- Q1 per-level summary, per family
    e0 = rows['E0']
    for fam in ('rot', 'trn'):
        u = 'deg' if fam == 'rot' else 'cm'
        lines = ['| ℓ (%s) | n | ΔPSNR mean (dB) | ΔPSNR min | ΔPSNR max | SSIM mean | LPIPS mean | depth L1 mean (m) | Δdepth L1 mean (m) '
                 '| valid depth fraction | d_px mean (px) | Gaussians mean | training (s) mean |' % u, '|' + '---|' * 13]
        lines.append('| 0 (E0) | 1 | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            f(0, 3), f(0, 3), f(0, 3), f(e0['SSIM'], 4), f(e0['LPIPS'], 4), f(e0['L1'], 4), f(0, 4, True), f(e0['valid'], 4),
            f(0, 2), f(e0['gauss'], 0), f(e0['train_s'], 1)))
        for l in FAM[fam]['levels']:
            a = G[(fam, False, l)]['agg']
            lines.append('| %g | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                l, G[(fam, False, l)]['n'], f(a['dPSNR']['mean'], 3), f(a['dPSNR']['min'], 3), f(a['dPSNR']['max'], 3),
                f(a['SSIM']['mean'], 4), f(a['LPIPS']['mean'], 4), f(a['L1']['mean'], 4), f(a['dL1']['mean'], 4, True),
                f(a['valid']['mean'], 4), f(a['dpx']['mean'], 2), f(a['gauss']['mean'], 0), f(a['train_s']['mean'], 1)))
        t['q1_' + fam] = lines
    lines = ['| family | ℓ | n | PSNR min–max (dB) | SSIM min–max | depth L1 min–max (m) | Δdepth L1 min–max (m) | Gaussians min–max |',
             '|---|---|---|---|---|---|---|---|']
    for fam in ('rot', 'trn'):
        for l in FAM[fam]['levels']:
            g = G[(fam, False, l)]
            if g['n'] < 2:
                continue
            a = g['agg']
            lines.append('| %s | %s | %d | %s | %s | %s | %s | %s |' % (fam, lv(fam, l), g['n'], mm(a['PSNR'], 3), mm(a['SSIM'], 4),
                                                                      mm(a['L1'], 4), mm(a['dL1'], 4, True), mm(a['gauss'], 0)))
    t['q1_range'] = lines
    # ---------------------------------------------------------------- all runs
    lines = ['| run | measured RMS | d_px mean (px) | PSNR (dB) | ΔPSNR (dB) | SSIM | LPIPS | depth L1 (m) | Δdepth L1 (m) | Gaussians | training (s) | all checks |',
             '|' + '---|' * 12]
    for n in run_order(R):
        r = rows[n]
        rms = '—' if r['rms'] is None else (f(r['rms'], 4) + ('°' if L.parse(n)[0] == 'rot' else ' cm'))
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            n, rms, f(r['dpx'], 2), f(r['PSNR'], 3), f(r['dPSNR'], 3), f(r['SSIM'], 4), f(r['LPIPS'], 4), f(r['L1'], 4),
            f(r['dL1'], 4, True), f(r['gauss'], 0), f(r['train_s'], 1), 'pass' if r['checks'] else 'FAIL'))
    t['runs'] = lines
    # ---------------------------------------------------------------- l_tol, crossing, depth auxiliary
    lines = ['| family | ℓ_tol (n) | mean ΔPSNR at ℓ_tol (dB) | next run level ℓ_b (n) | mean ΔPSNR at ℓ_b (dB) | 1-dB crossing (interpolated) | depth auxiliary: largest ℓ with mean Δdepth L1 ≤ 0.02 m |',
             '|---|---|---|---|---|---|---|']
    for fam in ('rot', 'trn'):
        F = FAM[fam]
        lt, ip, lvls = F['l_tol'], F['interp'], F['levels']
        lb = lvls[lvls.index(lt) + 1]
        lines.append('| %s | %s (n = %d) | %s | %s (n = %d) | %s | %s | %s |' % (
            fam, lv(fam, lt), G[(fam, False, lt)]['n'], f(F['mean_dPSNR'][lvls.index(lt)], 3), lv(fam, lb), G[(fam, False, lb)]['n'],
            f(F['mean_dPSNR'][lvls.index(lb)], 3), ('%s%s' % (f(ip['value'], 3), UNIT[fam])) if ip['value'] else ip['reason'],
            lv(fam, F['depth_aux'])))
    t['tol'] = lines
    # ---------------------------------------------------------------- slopes / abrupt drop
    for fam in ('rot', 'trn'):
        F = FAM[fam]
        lines = ['| segment | mean ΔPSNR from → to (dB) | octaves log₂(ℓ_k+1/ℓ_k) | s_k (dB/octave) |', '|---|---|---|---|']
        for k, s in enumerate(F['drop']['segments']):
            lines.append('| %s → %s | %s → %s | %s | %s |' % (lv(fam, s['from']), lv(fam, s['to']), f(F['mean_dPSNR'][k], 3),
                                                               f(F['mean_dPSNR'][k + 1], 3), f(math.log2(s['to'] / s['from']), 3), f(s['slope'], 3)))
        t['slopes_' + fam] = lines
    lines = ['| family | s_max (dB/octave) | segment with s_max | median of the other slopes | s_max / median | s_max ≥ 2 | s_max ≥ 2 × median | mean curve non-decreasing | result (§7.2) |',
             '|---|---|---|---|---|---|---|---|---|']
    for fam in ('rot', 'trn'):
        d = FAM[fam]['drop']
        s = d['segments'][d['k_max']]
        res = {'abrupt': 'abrupt-drop interval in this scan: %s–%s' % (lv(fam, s['from']), lv(fam, s['to'])),
               'smooth': 'smooth decline within the tested range (s_max %s dB/octave)' % f(d['s_max'], 3),
               'non-monotonic': 'no abrupt-drop interval by the definition; mean curve non-monotonic'}[d['verdict']]
        lines.append('| %s | %s | %s → %s | %s | %s | %s | %s | %s | %s |' % (
            fam, f(d['s_max'], 3), lv(fam, s['from']), lv(fam, s['to']), f(d['median_others'], 3), f(d['ratio'], 2),
            'yes' if d['s_max'] >= L.ABRUPT_MIN else 'no', 'yes' if d['s_max'] >= L.ABRUPT_RATIO * d['median_others'] else 'no',
            'yes' if d['monotonic'] else 'no', res))
    t['drop'] = lines
    # ---------------------------------------------------------------- n = 1 levels; depth L1 decreasing segments
    lines = ['| family | run levels with n = 1 (draw 0 only) | segments where the mean depth L1 decreases |', '|---|---|---|']
    for fam in ('rot', 'trn'):
        lv1 = [l for l in FAM[fam]['levels'] if G[(fam, False, l)]['n'] == 1]
        dec = ['%s → %s (%s → %s m)' % (lv(fam, a), lv(fam, b), f(G[(fam, False, a)]['agg']['L1']['mean'], 4), f(G[(fam, False, b)]['agg']['L1']['mean'], 4))
               for a, b in FAM[fam]['depth_decreasing']]
        lines.append('| %s | %s | %s |' % (fam, ', '.join(lv(fam, l) for l in lv1), '; '.join(dec) if dec else 'none'))
    t['n1_depth'] = lines
    # ---------------------------------------------------------------- F2 INIT
    P = json.load(open(os.path.join(TR, 'init_pairs.json')))['pairs']
    lines = ['| INIT run | paired clean-cloud run | level n | ΔPSNR (dB) | ΔSSIM | ΔLPIPS | Δdepth L1 (m) | ΔGaussians | level PSNR min–max (dB) | level depth L1 min–max (m) |',
             '|---|---|---|---|---|---|---|---|---|---|']
    for p in P:
        rng = (lambda a, b, nd: f(a, nd) if a == b else '%s–%s' % (f(a, nd), f(b, nd)))
        lines.append('| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |' % (
            p['init_run'], p['clean_run'], p['level_n'], f(p['dPSNR_init_minus_clean_dB'], 3, True), f(p['dSSIM_init_minus_clean'], 4, True),
            f(p['dLPIPS_init_minus_clean'], 4, True), f(p['dDepthL1_init_minus_clean_m'], 4, True), f(p['dGaussians_init_minus_clean'], 0, True),
            rng(p['level_PSNR_min'], p['level_PSNR_max'], 3), rng(p['level_depthL1_min_m'], p['level_depthL1_max_m'], 4)))
    t['init'] = lines
    lines = ['| INIT run | PSNR (dB) | depth L1 (m) | Gaussians | points after voxel filter | points in the cloud | 300,000 cap applied |',
             '|---|---|---|---|---|---|---|']
    for p in P:
        lines.append('| %s | %s | %s | %s | %s | %s | %s |' % (p['init_run'], f(p['PSNR_init'], 3), f(p['depthL1_init_m'], 4), f(p['gaussians_init'], 0),
                                                              f(p['init_n_after_voxel'], 0), f(p['init_points_n'], 0), 'yes' if p['init_cap_applied'] else 'no'))
    t['init_abs'] = lines
    # ---------------------------------------------------------------- cost
    Q = json.load(open(os.path.join(TR, 'queue_walltimes.json')))
    lines = ['| queue log | runs listed | exit | wall time (s) |', '|---|---|---|---|']
    for q in Q['queues']:
        lines.append('| %s | %d | %d | %s |' % (os.path.basename(q['log']), q['runs_listed'], q['exit'], f(q['wall_s'], 0)))
    lines.append('| total | | | %s (%s h) |' % (f(Q['total_wall_s'], 0), f(Q['total_wall_h'], 2)))
    t['cost_queues'] = lines
    lines = ['| block | runs | training wall time min–max (s) | peak memory, training, nvidia-smi min–max (MiB) | torch peak allocated, training, min–max (MiB) | final Gaussians min–max |',
             '|---|---|---|---|---|---|']
    blocks = [('E0', ['E0'])]
    for fam in ('rot', 'trn'):
        blocks.append((fam, [n for n in rows if n != 'E0' and L.parse(n)[0] == fam and not L.parse(n)[1]]))
    blocks.append(('INIT', [n for n in rows if n != 'E0' and L.parse(n)[1]]))
    for name, rs in blocks:
        def r2(key, nd):
            v = [rows[n][key] for n in rs]
            return f(min(v), nd) if min(v) == max(v) else '%s–%s' % (f(min(v), nd), f(max(v), nd))
        lines.append('| %s | %d | %s | %s | %s | %s |' % (name, len(rs), r2('train_s', 1), r2('vram', 0), r2('torch_alloc', 1), r2('gauss', 0)))
    t['cost_runs'] = lines
    # ---------------------------------------------------------------- Q3 fixed views (draw 0 of the representative levels)
    lines = ['| condition | V-mid PSNR (dB) | V-mid depth L1 (m) | V-near PSNR (dB) | V-near depth L1 (m) | V-far PSNR (dB) | V-far depth L1 (m) |',
             '|---|---|---|---|---|---|---|']
    for n in FIXED_RUNS:
        fv = {v['tag']: v for v in json.load(open(os.path.join(TR, n, 'fixed_views.json')))['views']}
        cells = []
        for tag in ('V-mid', 'V-near', 'V-far'):
            cells += [f(fv[tag]['unified']['PSNR'], 3), f(fv[tag]['depth_L1_m'], 4)]
        lines.append('| %s | %s |' % (n, ' | '.join(cells)))
    t['fixed'] = lines
    return t


FIXED_RUNS = ['E0', 'rot_0p125deg_d0', 'rot_0p25deg_d0', 'rot_1deg_d0', 'rot_4deg_d0', 'trn_0p5cm_d0', 'trn_4cm_d0', 'trn_16cm_d0',
              'init_rot_0p25deg_d0', 'init_rot_1deg_d0', 'init_trn_0p5cm_d0', 'init_trn_4cm_d0']

if __name__ == '__main__':
    for k, v in tables().items():
        print('## ' + k)
        print('\n'.join(v))
        print()
