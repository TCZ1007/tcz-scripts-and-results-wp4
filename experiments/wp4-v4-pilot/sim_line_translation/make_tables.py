import json, sys
R = json.load(open('results.json'))
ROT = ['0.0', '0.1', '0.3', '0.6']
def g(s, key, d=3):
    v = s['result'].get(key)
    return '–' if v is None else (f'{v:.{d}f}' if v < 100 else f'{v:.0f}')
def sel(name, **kw):
    return [s for s in R if s['name'] == name and all(s.get(k) == v for k, v in kw.items())]

print('## E1 points only: translation RMSE cm (median cm)\n')
print('| scene | N | outl. | (a) RANSAC+Kabsch [rot med °] | (c) 6-DoF reproj [rot med °] | (a2) 3D-3D known R: 0° / 0.1° / 0.3° / 0.6° | (b) t-only reproj known R: 0° / 0.1° / 0.3° / 0.6° |')
print('|---|---|---|---|---|---|---|')
for name in ('E1', 'E1planar'):
    for s in sel(name):
        a = f"{g(s,'a_kabsch|t|rmse_cm')} ({g(s,'a_kabsch|t|med_cm')}) [{g(s,'a_kabsch|rot|med_deg')}]"
        c = f"{g(s,'c_pts_6dof|t|rmse_cm')} ({g(s,'c_pts_6dof|t|med_cm')}) [{g(s,'c_pts_6dof|rot|med_deg')}]"
        a2 = ' / '.join(g(s, f'a2_3d3d_knownR|{r}|t|rmse_cm') for r in ROT)
        b = ' / '.join(g(s, f'b_pts_tonly|{r}|t|rmse_cm') for r in ROT)
        print(f"| {'0.5–3 m' if name=='E1' else 'planar 1.5 m'} | {s['N']} | {int(s['pout']*100)} % | {a} | {c} | {a2} | {b} |")

print('\n## E1 lateral / axial split (RMSE cm), 20 % outliers\n')
print('| N | (a) lat / ax | (b, 0°) lat / ax | (b, 0.3°) lat / ax | (c) lat / ax |')
print('|---|---|---|---|---|')
for s in sel('E1', pout=0.2):
    print(f"| {s['N']} | {g(s,'a_kabsch|rmse_lat_cm')} / {g(s,'a_kabsch|rmse_ax_cm')} | {g(s,'b_pts_tonly|0.0|rmse_lat_cm')} / {g(s,'b_pts_tonly|0.0|rmse_ax_cm')} | {g(s,'b_pts_tonly|0.3|rmse_lat_cm')} / {g(s,'b_pts_tonly|0.3|rmse_ax_cm')} | {g(s,'c_pts_6dof|rmse_lat_cm')} / {g(s,'c_pts_6dof|rmse_ax_cm')} |")

print('\n## E2 lines only (ideal 3D line), known R: RMSE cm [median cm] {RMSE with 2 cm prior}\n')
for lout in (0.0, 0.1):
    for sig in (0.2, 0.3, 0.5):
        print(f'\n### line outliers {int(lout*100)} %, sigma_l = {sig} px\n')
        print('| config | K | rot 0° | rot 0.1° | rot 0.3° | rot 0.6° | 6-DoF lines only: t RMSE [med] cm, rot med ° |')
        print('|---|---|---|---|---|---|---|')
        for mode in ('mixed', 'parallel'):
            for s in sel('E2', mode=mode, sig_l=sig, lout=lout):
                cells = [f"{g(s,f'd_lines_tonly|{r}|t|rmse_cm')} [{g(s,f'd_lines_tonly|{r}|t|med_cm')}] {{{g(s,f'dp_lines_tonly_prior|{r}|t|rmse_cm')}}}" for r in ROT]
                d6 = f"{g(s,'d6_lines_6dof|t|rmse_cm')} [{g(s,'d6_lines_6dof|t|med_cm')}], {g(s,'d6_lines_6dof|rot|med_deg')}" if 'd6' in s['est'] else '–'
                print(f"| {mode} | {s['K']} | " + ' | '.join(cells) + f" | {d6} |")
print('\n### other direction mixes (sigma_l 0.3, no outliers)\n')
print('| config | K | rot 0° | rot 0.3° |')
print('|---|---|---|---|')
for mode in ('allpar', 'table'):
    for s in sel('E2', mode=mode):
        cells = [f"{g(s,f'd_lines_tonly|{r}|t|rmse_cm')} [{g(s,f'd_lines_tonly|{r}|t|med_cm')}] {{{g(s,f'dp_lines_tonly_prior|{r}|t|rmse_cm')}}}" for r in ('0.0','0.3')]
        print(f"| {mode} | {s['K']} | " + ' | '.join(cells) + " |")

print('\n## E3 source of the 3D line (mixed, sigma_l 0.3, no outliers): RMSE cm [median]\n')
print('| 3D line source | K | rot 0° | rot 0.3° | lat / ax at 0° |')
print('|---|---|---|---|---|')
for s in sel('E3'):
    cells = [f"{g(s,f'd_lines_tonly|{r}|t|rmse_cm')} [{g(s,f'd_lines_tonly|{r}|t|med_cm')}]" for r in ('0.0','0.3')]
    print(f"| {s['source']} | {s['K']} | " + ' | '.join(cells) + f" | {g(s,'d_lines_tonly|0.0|rmse_lat_cm')} / {g(s,'d_lines_tonly|0.0|rmse_ax_cm')} |")

for name in ('E4', 'E4hard'):
    print(f'\n## {name} lines + points: translation RMSE cm [median]\n')
    print('| N | K | config | (a) Kabsch [rot med°] | (c) pts 6-DoF [rot med°] | (e6) pts+lines 6-DoF [rot med°] | known R 0°: (b) pts / (d) lines / (e) both | known R 0.3°: (b) / (d) / (e) | known R 0.6°: (b) / (d) / (e) |')
    print('|---|---|---|---|---|---|---|---|---|')
    for s in sel(name):
        a = f"{g(s,'a_kabsch|t|rmse_cm')} [{g(s,'a_kabsch|t|med_cm')}] [{g(s,'a_kabsch|rot|med_deg')}]"
        c = f"{g(s,'c_pts_6dof|t|rmse_cm')} [{g(s,'c_pts_6dof|t|med_cm')}] [{g(s,'c_pts_6dof|rot|med_deg')}]"
        e6 = f"{g(s,'e6_both_6dof|t|rmse_cm')} [{g(s,'e6_both_6dof|t|med_cm')}] [{g(s,'e6_both_6dof|rot|med_deg')}]"
        tr = []
        for r in ('0.0', '0.3', '0.6'):
            tr.append(f"{g(s,f'b_pts_tonly|{r}|t|rmse_cm')} [{g(s,f'b_pts_tonly|{r}|t|med_cm')}] / {g(s,f'd_lines_tonly|{r}|t|rmse_cm')} [{g(s,f'd_lines_tonly|{r}|t|med_cm')}] / {g(s,f'e_both_tonly|{r}|t|rmse_cm')} [{g(s,f'e_both_tonly|{r}|t|med_cm')}]")
        print(f"| {s['N']} | {s['K']} | {s['mode']} | {a} | {c} | {e6} | " + ' | '.join(tr) + ' |')

print('\n## E5 covariance formula check (plain LS, exact R, ideal 3D, sigma_l 0.3): RMSE cm\n')
print('| config | K | formula sqrt(mean trace cov) | Monte Carlo RMSE | MC median | MC lat / ax |')
print('|---|---|---|---|---|---|')
for s in sel('E5'):
    print(f"| {s['mode']} | {s['K']} | {g(s,'theory|rmse_cm')} | {g(s,'d_lines_LS_exactR|t|rmse_cm')} | {g(s,'d_lines_LS_exactR|t|med_cm')} | {g(s,'d_lines_LS_exactR|rmse_lat_cm')} / {g(s,'d_lines_LS_exactR|rmse_ax_cm')} |")
print('\nseeds:', sorted(set((s['name'], s['seed']) for s in R)))
