"""WP2 result computations, independent of scripts/81_summarize_scan.py's `groups`.

Reads the per-run files remote-mirror/logs/train/<run>/summary.json directly (run list = directories with a
summary.json whose name is E0, rot_*, trn_* or init_*; the `scan_negctl*` / `init_negctl` folders are skipped),
groups them by (family, init, level) itself and applies the frozen definitions of EXPERIMENT_PLAN.md §7.2 verbatim:

- l_tol: largest run level such that it and every smaller run level has mean dPSNR (E0 - run) <= 1.0 dB.
- interpolated 1-dB crossing: between l_tol and the next larger run level l_b, linear in log(l).
- depth auxiliary: the same rule with mean dDepthL1 (run - E0) <= 0.02 m.
- abrupt-drop interval: slopes s_k = (dPSNR_{k+1} - dPSNR_k) / log2(l_{k+1}/l_k) on the sorted mean curve
  (level 0 excluded); abrupt iff s_max >= 2 dB/octave AND s_max >= 2 * median(other slopes)
  (ties for the max: the segment with the smallest levels); otherwise "smooth" if the mean curve is
  non-decreasing, else "non-monotonic" with the decreasing segments.

Stdlib only, deterministic. Used by results_tables.py and results_check.py.
"""
import json, math, os, re, statistics

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # wp2-pose-jitter/
M = H  # pub-vamr layout
TR = os.path.join(M, 'logs', 'train')
RUN_RE = re.compile(r'^(?:(init)_)?(rot|trn)_(\d+(?:p\d+)?)(deg|cm)_d(\d)$')
TOL_DB = 1.0            # §7.2
TOL_DEPTH_M = 0.02      # §7.2 depth auxiliary
ABRUPT_MIN = 2.0        # §7.2, dB/octave
ABRUPT_RATIO = 2.0      # §7.2


def load_runs(train_dir=TR):
    runs = {}
    for name in sorted(os.listdir(train_dir)):
        p = os.path.join(train_dir, name, 'summary.json')
        if not os.path.isfile(p):
            continue
        if name != 'E0' and not RUN_RE.match(name):
            continue
        runs[name] = json.load(open(p))
    return runs


def parse(name):
    m = RUN_RE.match(name)
    init, fam, lvl, unit, draw = m.groups()
    return fam, bool(init), float(lvl.replace('p', '.')), unit, int(draw)


def row(s, e0):
    """the per-run values used in WP2 (unrounded)"""
    d = s['depth']
    nm = s['noise_measured']
    meas = nm.get('measured_deg') or nm.get('measured_cm') or {}
    return {
        'PSNR': s['unified_PSNR'], 'SSIM': s['unified_SSIM'], 'LPIPS': s['unified_LPIPS_VGG'],
        'dPSNR': e0['unified_PSNR'] - s['unified_PSNR'], 'dSSIM': e0['unified_SSIM'] - s['unified_SSIM'],
        'dLPIPS': s['unified_LPIPS_VGG'] - e0['unified_LPIPS_VGG'],
        'L1': d['frame_mean_L1'], 'dL1': d['frame_mean_L1'] - e0['depth']['frame_mean_L1'],
        'AbsRel': d['frame_mean_AbsRel'], 'RMSE': d['frame_mean_RMSE'], 'delta125': d['frame_mean_delta125'],
        'valid': d['valid_frac_mean'], 'alpha_masked': d['frac_alpha_masked_mean'],
        'median_pred': d['median_pred_valid_m_over_frames'],
        'dpx': (nm.get('d_px') or {}).get('d_px_mean'), 'rms': meas.get('rms'),
        'rms_ratio': nm.get('measured_rms_over_nominal'),
        'gauss': s['final_gaussians_checkpoint'], 'train_s': s['stage_wall_s']['train'],
        'vram': s['vram_peak_nvidia_smi_MiB']['train'], 'torch_alloc': s['torch_max_allocated_MiB']['train'],
        'checks': s['all_checks_pass'],
    }


def compute(train_dir=TR):
    runs = load_runs(train_dir)
    e0 = runs['E0']
    rows = {n: row(s, e0) for n, s in runs.items()}
    groups = {}
    for n in runs:
        if n == 'E0':
            continue
        fam, init, lvl, unit, draw = parse(n)
        groups.setdefault((fam, init, lvl), {'unit': unit, 'runs': []})['runs'].append(n)
    G = {}
    for k, g in groups.items():
        rs = sorted(g['runs'], key=lambda n: parse(n)[4])
        agg = {}
        for key in rows[rs[0]]:
            vals = [rows[r][key] for r in rs]
            if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
                agg[key] = {'mean': sum(vals) / len(vals), 'min': min(vals), 'max': max(vals)}
        G[k] = {'unit': g['unit'], 'runs': rs, 'n': len(rs), 'draws': [parse(r)[4] for r in rs], 'agg': agg}
    fam_out = {}
    for fam in ('rot', 'trn'):
        lv = sorted(l for (f, i, l) in G if f == fam and not i)
        mean = [G[(fam, False, l)]['agg']['dPSNR']['mean'] for l in lv]
        meanL1 = [G[(fam, False, l)]['agg']['dL1']['mean'] for l in lv]
        fam_out[fam] = {'levels': lv, 'mean_dPSNR': mean, 'mean_dL1': meanL1,
                        'l_tol': tol(lv, mean, TOL_DB), 'interp': interp(lv, mean, TOL_DB),
                        'depth_aux': tol(lv, meanL1, TOL_DEPTH_M), 'drop': drop(lv, mean),
                        'mean_L1': [G[(fam, False, l)]['agg']['L1']['mean'] for l in lv]}
        mL = fam_out[fam]['mean_L1']
        fam_out[fam]['depth_decreasing'] = [(lv[k], lv[k + 1]) for k in range(len(lv) - 1) if mL[k + 1] < mL[k]]
    return {'runs': runs, 'rows': rows, 'groups': G, 'family': fam_out}


def tol(lv, mean, thr):
    best = None
    for l, m in zip(lv, mean):
        if m <= thr:
            best = l
        else:
            break
    return best


def interp(lv, mean, thr):
    t = tol(lv, mean, thr)
    if t is None:
        return {'value': None, 'reason': 'smallest level already exceeds 1 dB'}
    i = lv.index(t)
    if i == len(lv) - 1:
        return {'value': None, 'reason': 'not exceeded within the tested range'}
    la, lb, ma, mb = lv[i], lv[i + 1], mean[i], mean[i + 1]
    x = math.log(la) + (thr - ma) / (mb - ma) * (math.log(lb) - math.log(la))
    return {'value': math.exp(x), 'between': (la, lb), 'dPSNR': (ma, mb)}


def drop(lv, mean):
    seg = []
    for k in range(len(lv) - 1):
        s = (mean[k + 1] - mean[k]) / math.log2(lv[k + 1] / lv[k])
        seg.append({'from': lv[k], 'to': lv[k + 1], 'slope': s})
    smax = max(x['slope'] for x in seg)
    kmax = min(k for k, x in enumerate(seg) if x['slope'] == smax)
    others = [x['slope'] for k, x in enumerate(seg) if k != kmax]
    med = statistics.median(others)
    abrupt = smax >= ABRUPT_MIN and smax >= ABRUPT_RATIO * med
    mono = all(mean[k + 1] >= mean[k] for k in range(len(mean) - 1))
    dec = [(x['from'], x['to']) for x in seg if x['slope'] < 0]
    if abrupt:
        verdict = 'abrupt'
    elif mono:
        verdict = 'smooth'
    else:
        verdict = 'non-monotonic'
    return {'segments': seg, 's_max': smax, 'k_max': kmax, 'median_others': med, 'ratio': smax / med if med else None,
            'abrupt': abrupt, 'monotonic': mono, 'decreasing': dec, 'verdict': verdict}


if __name__ == '__main__':
    r = compute()
    for fam, f in r['family'].items():
        print(fam, 'l_tol', f['l_tol'], 'interp', f['interp'], 'depth_aux', f['depth_aux'])
        d = f['drop']
        for s in d['segments']:
            print('   %g -> %g  slope %.4f' % (s['from'], s['to'], s['slope']))
        print('   s_max %.4f k %d median_others %.4f ratio %.3f verdict %s mono %s' % (
            d['s_max'], d['k_max'], d['median_others'], d['ratio'], d['verdict'], d['monotonic']))
