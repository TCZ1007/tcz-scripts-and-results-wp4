"""Recompute every table in refine-logs/EXPERIMENT_RESULTS.md from the mirrored result files.
Usage: python3 scripts/analyze_results.py remote-mirror   (run from nerfstudio-reproduce/)
Independent checks (an assert stops the script): per_view means == results.json for all three metrics;
all metric key sets are the same 32 PNGs; names.txt == official SPLIT == E0 test_views.txt; the 32-view GT hash
manifest (remote scripts/70_gt_hash_manifest.py) is re-checked here from its raw rows, not from its summary."""
import csv, json, math, os, statistics as st, sys
from collections import defaultdict
R = sys.argv[1]  # nerfstudio-reproduce/remote-mirror
G = os.path.join(R, '..', '3dgs-reproduce')  # pub-vamr layout
def pv(path):
    d = json.load(open(path)); (k,v), = d.items(); return k, v
def res(path):
    d = json.load(open(path)); (k,v), = d.items(); return k, v
runs = {
 'E0':  f'{R}/outputs/E0_gt_sensitivity/e0_gt',
 'E0t': f'{R}/outputs/E0_gt_sensitivity/turbo_gt',
 'N0':  f'{R}/outputs/N0_truck_default/unified',
 'N0t': f'{R}/outputs/N0_truck_default/unified_gt_turbo',
 'N0b': f'{R}/outputs/N0b_truck_rerun/unified',
 'N0bt':f'{R}/outputs/N0b_truck_rerun/unified_gt_turbo',
 'N2':  f'{R}/outputs/N2_truck_camopt/unified',
 'N2t': f'{R}/outputs/N2_truck_camopt/unified_gt_turbo',
}
P, M = {}, {}
for n, p in runs.items():
    k, v = pv(p + '/per_view.json'); P[n] = v
    k2, m = res(p + '/results.json'); M[n] = m
    # consistency: mean of per-view == results.json
    for met in ('PSNR','SSIM','LPIPS'):
        mean = sum(v[met].values())/len(v[met])
        assert abs(mean - m[met]) < 1e-5, (n, met, mean, m[met])
    assert set(m) == {'PSNR', 'SSIM', 'LPIPS'}, (n, m.keys())
    print(n, k, k2, {m_: round(m[m_],5) for m_ in m})
names = sorted(P['E0']['PSNR'])
assert names == [f'{i:05d}.png' for i in range(32)]
assert all(sorted(P[n][met]) == names for n in P for met in ('PSNR', 'SSIM', 'LPIPS'))

# test list: official SPLIT == E0's test_views.txt == every names.txt used here (ordered)
lines = lambda p: [l.strip() for l in open(p) if l.strip()]
split = lines(f'{G}/outputs/SPLIT_truck_llffhold8.txt')
assert len(split) == 32 and lines(f'{G}/logs/train/E0_truck_default/test_views.txt') == split
for n, p in runs.items():
    assert lines(p + '/names.txt') == split, n
print('test list: 32 names, SPLIT == E0 test_views == all names.txt')

# E0b (official same-seed rerun) from its own results.json
_, E0pub = res(f'{G}/outputs/E0_truck_default/results.json')
_, E0b = res(f'{G}/outputs/E0b_truck_curves/results.json')
assert all(abs(E0pub[m_] - M['E0'][m_]) < 1e-6 for m_ in E0pub)  # recomputation == published E0
print('E0b - E0', {m_: round(E0b[m_] - E0pub[m_], 6) for m_ in E0pub})
for m_ in ('SSIM', 'LPIPS'):
    g = abs(M['N0'][m_] - M['E0'][m_])
    print(f'{m_}: |N0-E0| / |N0b-N0| = {g / abs(M["N0b"][m_] - M["N0"][m_]):.2f}x ; / |E0b-E0| = {g / abs(E0b[m_] - E0pub[m_]):.2f}x')

# GT byte identity, re-derived from the raw manifest rows
H = defaultdict(dict)
for r in csv.DictReader(open(f'{R}/logs/audit/gt_hash_manifest.tsv'), delimiter='\t'):
    H[(r['dir'], r['kind'])][r['png']] = (r['view'], r['sha256'])
for (d, kind), m_ in H.items():
    assert sorted(m_) == names and [m_[x][0] for x in names] == split, (d, kind)
same = lambda a, b: sum(H[a][x][1] == H[b][x][1] for x in names)
for run in ('N0_truck_default', 'N0b_truck_rerun', 'N2_truck_camopt'):
    assert same((f'{run}/unified', 'gt'), ('E0_official', 'gt')) == 32, run
    assert same((f'{run}/unified', 'renders'), (f'{run}/unified_gt_turbo', 'renders')) == 32, run
assert same(('E0_gt_sensitivity/e0_gt', 'gt'), ('E0_official', 'gt')) == 32
assert same(('E0_gt_sensitivity/e0_gt', 'renders'), ('E0_official', 'renders')) == 32
assert sum(H[('N0_truck_default/unified', 'gt')][x][1] != H[('N0_truck_default/unified_gt_turbo', 'gt')][x][1] for x in names) == 32
# the three fig1 views pulled locally hash to the same values as the manifest
fs = os.path.join(R, '..', 'figures', 'data', 'SHA256SUMS.remote')
if os.path.exists(fs):
    for l in open(fs):
        h, f = l.split()
        if f.startswith('views/E0_gt_'):
            assert H[('E0_official', 'gt')][f[len('views/E0_gt_'):]][1] == h, f
print('GT manifest: main GT == E0 official GT 32/32 for N0/N0b/N2 and E0_gt_sensitivity; turbo GT differs 32/32')
print()
print('== 2x2 sign check (N0-E0) ==')
for met in ('PSNR','SSIM','LPIPS'):
    a = M['N0'][met]-M['E0'][met]; b = M['N0t'][met]-M['E0t'][met]
    print(met, f'E0GT {a:+.5f}  turboGT {b:+.5f}  same_sign={a*b>0}')
def binom_two_sided(k, n):
    # exact two-sided sign test p
    from math import comb
    tail = sum(comb(n,i) for i in range(0, min(k,n-k)+1))/2**n
    return min(1.0, 2*tail)
def cmp(a, b, label):
    print(f'\n== per-view {label} ==')
    out = {}
    for met in ('PSNR','SSIM','LPIPS'):
        d = [P[a][met][x]-P[b][met][x] for x in names]
        better = sum(1 for x in d if (x>0 if met!='LPIPS' else x<0))
        worse = sum(1 for x in d if (x<0 if met!='LPIPS' else x>0))
        ties = 32-better-worse
        xs = [P[b][met][x] for x in names]; ys=[P[a][met][x] for x in names]
        mx,my = st.mean(xs), st.mean(ys)
        r = sum((x-mx)*(y-my) for x,y in zip(xs,ys))/math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))
        out[met]=d
        print(f'{met}: mean {st.mean(d):+.5f} median {st.median(d):+.5f} sd {st.stdev(d):.5f} min {min(d):+.5f} ({names[d.index(min(d))]}) max {max(d):+.5f} ({names[d.index(max(d))]}) | {a} better {better} worse {worse} tie {ties} | sign-test p {binom_two_sided(better, better+worse):.2e} (descriptive only) | pearson r({a},{b}) {r:.4f}')
    return out
dN0E0 = cmp('N0','E0','N0 - E0 (E0 GT)')
dN0bN0 = cmp('N0b','N0','N0b - N0 (E0 GT)')
dN0bE0 = cmp('N0b','E0','N0b - E0 (E0 GT)')
dN2N0 = cmp('N2','N0','N2 - N0 (E0 GT)')
cmp('N0t','E0t','N0 - E0 (turbo GT)')
# consistency of per-view sign between N0-E0 and N0b-E0
print('\n== per-view sign agreement N0-E0 vs N0b-E0 ==')
for met in ('PSNR','SSIM','LPIPS'):
    agree = sum(1 for x,y in zip(dN0E0[met], dN0bE0[met]) if x*y>0)
    print(met, agree, '/32')
# per-view abs size compare: |N0-E0| vs |N0b-N0|
print('\n== mean |diff| per view ==')
for met in ('PSNR','SSIM','LPIPS'):
    print(met, 'N0-E0', round(st.mean(abs(x) for x in dN0E0[met]),5), 'N0b-N0', round(st.mean(abs(x) for x in dN0bN0[met]),5), 'N2-N0', round(st.mean(abs(x) for x in dN2N0[met]),5))
print('\n== full per-view table (E0 GT) ==')
print('view, E0 PSNR, N0 PSNR, d, E0 SSIM, N0 SSIM, d, E0 LPIPS, N0 LPIPS, d, N0b-N0 PSNR, N2-N0 PSNR')
for i,x in enumerate(names):
    e,n,b,t = P['E0'],P['N0'],P['N0b'],P['N2']
    print(f"{x}|{e['PSNR'][x]:.3f}|{n['PSNR'][x]:.3f}|{n['PSNR'][x]-e['PSNR'][x]:+.3f}|{e['SSIM'][x]:.4f}|{n['SSIM'][x]:.4f}|{n['SSIM'][x]-e['SSIM'][x]:+.4f}|{e['LPIPS'][x]:.4f}|{n['LPIPS'][x]:.4f}|{n['LPIPS'][x]-e['LPIPS'][x]:+.4f}|{b['PSNR'][x]-n['PSNR'][x]:+.3f}|{t['PSNR'][x]-n['PSNR'][x]:+.3f}")

print('\n== MD per-view table ==')
jpg = [l.strip() for l in open(f'{R}/logs/train/N0_truck_default/names.txt') if l.strip()]
assert len(jpg)==32
assert [l.strip() for l in open(f'{R}/logs/train/N0b_truck_rerun/names.txt') if l.strip()]==jpg
assert [l.strip() for l in open(f'{R}/logs/train/N2_truck_camopt/names.txt') if l.strip()]==jpg
re = json.load(open(f'{R}/logs/train/N0_truck_default/render_export.json'))
assert [p['name'] for p in re['per_view']]==jpg and all(p['main_gt_bytes_equal_e0'] for p in re['per_view'])
print('| # | 视角 | E0 PSNR | N0 PSNR | Δ | E0 SSIM | N0 SSIM | Δ | E0 LPIPS | N0 LPIPS | Δ | N0b−N0 PSNR |')
print('|---|---|---|---|---|---|---|---|---|---|---|---|')
for i,x in enumerate(names):
    e,n,b = P['E0'],P['N0'],P['N0b']
    print(f"| {x[:-4]} | {jpg[i]} | {e['PSNR'][x]:.3f} | {n['PSNR'][x]:.3f} | {n['PSNR'][x]-e['PSNR'][x]:+.3f} | {e['SSIM'][x]:.4f} | {n['SSIM'][x]:.4f} | {n['SSIM'][x]-e['SSIM'][x]:+.4f} | {e['LPIPS'][x]:.4f} | {n['LPIPS'][x]:.4f} | {n['LPIPS'][x]-e['LPIPS'][x]:+.4f} | {b['PSNR'][x]-n['PSNR'][x]:+.3f} |")
print('\n== N2 per-view ==')
print('| # | 视角 | N0 PSNR | N2 PSNR | Δ | N0 SSIM | N2 SSIM | Δ | N0 LPIPS | N2 LPIPS | Δ |')
print('|---|---|---|---|---|---|---|---|---|---|---|')
for i,x in enumerate(names):
    n,t = P['N0'],P['N2']
    print(f"| {x[:-4]} | {jpg[i]} | {n['PSNR'][x]:.3f} | {t['PSNR'][x]:.3f} | {t['PSNR'][x]-n['PSNR'][x]:+.3f} | {n['SSIM'][x]:.4f} | {t['SSIM'][x]:.4f} | {t['SSIM'][x]-n['SSIM'][x]:+.4f} | {n['LPIPS'][x]:.4f} | {t['LPIPS'][x]:.4f} | {t['LPIPS'][x]-n['LPIPS'][x]:+.4f} |")
# ranges per run
print('\n== per-run ranges ==')
for r in ('E0','N0','N0b','N2'):
    print(r, {m:(round(min(P[r][m].values()),4), round(max(P[r][m].values()),4), round(st.stdev(P[r][m].values()),4)) for m in ('PSNR','SSIM','LPIPS')})
# N0b-E0 turbo
print('N0b-E0 turbo', {m: round(M['N0bt'][m]-M['E0t'][m],5) for m in M['E0t']}, 'E0GT', {m: round(M['N0b'][m]-M['E0'][m],5) for m in M['E0']})
print('N2-E0', {m: round(M['N2'][m]-M['E0'][m],5) for m in M['E0']})
