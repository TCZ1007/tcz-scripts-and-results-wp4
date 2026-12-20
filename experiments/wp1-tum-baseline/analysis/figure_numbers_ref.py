"""Independent recomputation of figures/data/figure_numbers.json (used by results_check.py, rule R1c).
Recomputes every value the figure scripts record from the raw run files (per_view.json, names.txt,
depth_metrics.json, loss.csv, gaussians.csv, config.yml, vram.csv, stages.tsv, run_meta.json, summary.json),
without importing the figure scripts or figure_numbers.json. The four fig1 values that need the pulled .npy / depth
PNG files (error_cap_m, {max,median,min}_no_depth_frac) are recomputed in image_values() with numpy + Pillow (an own
implementation: valid mask as in tum_lib, 99th percentile by sorting with linear interpolation); the caller also
checks the sha256 of the pulled files against figures/data/SHA256SUMS.remote."""
import csv, json, os, re, statistics as st
from datetime import datetime, timezone, timedelta

RUNS = [('B0', 'B0_A'), ('B0b', 'B0b_A'), ('B1', 'B1_A')]


def image_values(H, pick_index):
    """fig1 image-derived values from figures/data/views/ (pulled, sha256-checked by the caller)."""
    import numpy as np
    from PIL import Image
    V = os.path.join(H, 'figures', 'data', 'views')
    errs, out = [], {}
    for role, i in pick_index.items():
        tag = '%05d' % i
        g = np.array(Image.open(os.path.join(V, 'gtdepth_%s.png' % tag)), dtype=np.float64) / 5000.0
        out[role + '_no_depth_frac'] = float((g == 0).sum()) / g.size
        for run in ('B0_A', 'B1_A'):
            pr = np.load(os.path.join(V, '%s_depth_m_%s.npy' % (run, tag))).astype(np.float64).reshape(g.shape)
            al = np.load(os.path.join(V, '%s_alpha_%s.npy' % (run, tag))).astype(np.float64).reshape(g.shape)
            ok = (g > 0) & (g >= 0.1) & (g <= 5.0) & (al >= 0.5) & np.isfinite(pr)
            errs.extend(np.abs(pr[ok] - g[ok]).tolist())
    errs.sort()
    k = (len(errs) - 1) * 0.99; lo = int(k)
    out['error_cap_m'] = errs[lo] + (errs[min(lo + 1, len(errs) - 1)] - errs[lo]) * (k - lo)
    return out


def reference(H):
    M = H  # pub-vamr layout
    pv = lambda r: list(json.load(open(f'{M}/outputs/{r}/unified/per_view.json')).values())[0]
    nm = lambda r: [l.strip() for l in open(f'{M}/outputs/{r}/unified/names.txt') if l.strip()]
    dfm = lambda r: json.load(open(f'{M}/logs/train/{r}/depth_metrics.json'))['per_frame']
    out = {}
    # fig1: selection rule on B0 per-view PSNR
    P = {lab: pv(r) for lab, r in RUNS}; DF = {lab: dfm(r) for lab, r in RUNS}
    idx = sorted(P['B0']['PSNR']); p0 = {x: P['B0']['PSNR'][x] for x in idx}
    med = st.median(p0.values())
    pick = {'max': max(idx, key=lambda x: p0[x]), 'min': min(idx, key=lambda x: p0[x]),
            'median': min(idx, key=lambda x: (abs(p0[x] - med), x))}
    f1 = {'median_B0_psnr': med, 'n_views': 3, 'n_test': len(nm('B0_A'))}
    for x in sorted(idx, key=lambda x: p0[x])[15:17]:
        f1['middle_' + x] = p0[x]
    for role, x in pick.items():
        i = idx.index(x); f1[role + '_index'] = i
        for lab in ('B0', 'B1'):
            for m in ('PSNR', 'SSIM', 'LPIPS'):
                f1[f'{role}_{lab}_{m}'] = P[lab][m][x]
            for m in ('L1', 'AbsRel', 'frac_valid'):
                f1[f'{role}_{lab}_{m}'] = DF[lab][i][m]
    f1.update(image_values(H, {role: idx.index(x) for role, x in pick.items()}))
    out['fig1'] = f1
    # fig2: per-frame differences
    f2 = {'n_frames': len(idx)}
    for name, D in (('PSNR', {lab: [P[lab]['PSNR'][x] for x in idx] for lab, _ in RUNS}),
                    ('L1', {lab: [f['L1'] for f in DF[lab]] for lab, _ in RUNS})):
        for a in ('B0b', 'B1'):
            d = [u - v for u, v in zip(D[a], D['B0'])]
            f2.update({f'{name}_{a}_mean': sum(d) / len(d), f'{name}_{a}_min': min(d), f'{name}_{a}_max': max(d),
                       f'{name}_{a}_meanabs': sum(abs(v) for v in d) / len(d),
                       f'{name}_{a}_npos': sum(v > 0 for v in d), f'{name}_{a}_nneg': sum(v < 0 for v in d)})
    out['fig2'] = f2
    # fig3: curves
    cfg = open(f'{M}/logs/train/B1_A/config.yml').read()
    num = lambda k: float(re.search(rf'^\s*{k}: ([0-9.]+)\s*$', cfg, re.M).group(1))
    rows = list(csv.DictReader(open(f'{M}/logs/train/B1_A/loss.csv')))
    steps = [int(r['step']) for r in rows]
    gaps = {b - a for a, b in zip(steps, steps[1:])}; assert len(gaps) == 1
    dl = [(int(r['step']), float(r['depth_loss'])) for r in rows if r['depth_loss']]
    f3 = {'dl_early': st.mean(v for s, v in dl if s < 100), 'dl_late': st.mean(v for s, v in dl if s >= 29900),
          'late_window_start': 29900, 'log_every': gaps.pop()}
    f3['window'] = 50 * f3['log_every']          # display window of the figure: 50 logged points
    f3.update({'resolution_schedule': num('resolution_schedule'), 'resolution_schedule_x2': 2 * num('resolution_schedule'),
               'num_downscales': num('num_downscales'), 'stop_split_at': num('stop_split_at'), 'weight': num('depth_lambda')})
    for lab, r in RUNS:
        g = list(csv.DictReader(open(f'{M}/logs/train/{r}/gaussians.csv')))
        gs, gc = [int(x['step']) for x in g], [int(x['gaussian_count']) for x in g]
        f3[lab + '_initial'], f3[lab + '_final'] = gc[0], gc[-1]
        f3[lab + '_last_change'] = max(gs[i] for i in range(1, len(gc)) if gc[i] != gc[i - 1])
        for i in range(1, len(gc)):
            if gc[i - 1] - gc[i] > 10000:
                f3[f'{lab}_drop_{gs[i - 1]}'] = gs[i - 1]; f3[f'{lab}_drop_to_{gs[i]}'] = gs[i]
    out['fig3'] = f3
    # fig4: memory (host clock +0100 in November)
    TZ = timezone(timedelta(hours=1)); f4 = {}
    meta = [json.load(open(f'{M}/logs/train/{r}/run_meta.json')) for _, r in RUNS]
    cfgs = [open(f'{M}/logs/train/{r}/config.yml').read() for _, r in RUNS]
    cn = lambda c, k: int(re.search(rf'^\s*{k}: (\d+)\s*$', c, re.M).group(1))
    one = lambda xs: (lambda s: s.pop() if len(s) == 1 else None)(set(xs))
    f4.update({'sample_ms': one(m['nvidia_smi_sample_ms'] for m in meta),
               'every_image': one(cn(c, 'steps_per_eval_image') for c in cfgs),
               'every_all': one(cn(c, 'steps_per_eval_all_images') for c in cfgs),
               'n_test': one(len(nm(r)) for _, r in RUNS)})
    for lab, r in RUNS:
        R = f'{M}/logs/train/{r}'
        t0, t1 = [(float(x['start_epoch']), float(x['end_epoch'])) for x in csv.DictReader(open(f'{R}/stages.tsv'), delimiter='\t') if x['stage'] == 'train'][0]
        S = json.load(open(f'{R}/summary.json')); tr = S['torch_max_reserved_MiB']['train']
        tm = []
        for x in csv.DictReader(open(f'{R}/vram.csv'), skipinitialspace=True):
            ts = datetime.strptime(x['timestamp'], '%Y/%m/%d %H:%M:%S.%f').replace(tzinfo=TZ).timestamp()
            if t0 <= ts <= t1:
                tm.append((ts - t0, int(x['memory_used_MiB'])))
        m = [v for _, v in tm]; k = m.index(max(m))
        f4.update({lab + '_n_samples': len(m), lab + '_n_below_reserved': sum(v < tr for v in m), lab + '_peak': max(m),
                   lab + '_peak_t': round(tm[k][0], 1), lab + '_reserved': tr})
        f4['idle'] = S['vram_idle_baseline_MiB']
    out['fig4'] = f4
    return out
