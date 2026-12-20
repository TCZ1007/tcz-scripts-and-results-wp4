"""Generate the WP1 result tables from the three summary.json files ONLY (B0_A, B0b_A, B1_A), mirrored in
wp1-tum-baseline/remote-mirror/logs/train/<run>/summary.json. Stdlib only, deterministic.
Used to write docs/results.md and refine-logs/EXPERIMENT_RESULTS.md, and re-run by results_check.py (R2), which
requires every generated line to appear verbatim in both documents.
Usage (from wp1-tum-baseline/): python3 scripts/results_tables.py [--mirror DIR]
"""
import json, os, sys

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = sys.argv[sys.argv.index('--mirror') + 1] if '--mirror' in sys.argv else H  # pub-vamr layout
RUNS = ('B0_A', 'B0b_A', 'B1_A')
S = {r: json.load(open(os.path.join(M, 'logs', 'train', r, 'summary.json'))) for r in RUNS}


def g(s, path):
    for k in path.split('/'):
        s = s[k]
    return s


# (label, summary path, decimals); differences use the same decimals, computed from the unrounded values
RENDER = [('PSNR (dB)', 'unified_PSNR', 3), ('SSIM', 'unified_SSIM', 4), ('LPIPS-VGG', 'unified_LPIPS_VGG', 4)]
DEPTH = [('L1 (m)', 'depth/frame_mean_L1', 4), ('AbsRel', 'depth/frame_mean_AbsRel', 4), ('RMSE (m)', 'depth/frame_mean_RMSE', 4),
         ('δ<1.25', 'depth/frame_mean_delta125', 4)]
DEPTH_CTX = [('valid pixel fraction, mean', 'depth/valid_frac_mean', 4), ('valid pixel fraction, min', 'depth/valid_frac_min', 4),
             ('median GT depth (m)', 'depth/median_gt_valid_m_over_frames', 4),
             ('median rendered depth (m)', 'depth/median_pred_valid_m_over_frames', 4)]
COST = [('training wall time (s)', 'stage_wall_s/train', 1), ('TB Train Total (s)', 'train_total_time_tb_s', 1),
        ('sum of per-step times (s)', 'iter_time_recovered_sum_s', 1), ('peak memory, training, nvidia-smi (MiB)', 'vram_peak_nvidia_smi_MiB/train', 0),
        ('torch peak allocated, training (MiB)', 'torch_max_allocated_MiB/train', 1), ('torch peak reserved, training (MiB)', 'torch_max_reserved_MiB/train', 1),
        ('final Gaussians', 'final_gaussians_checkpoint', 0)]
NSEVAL = [('PSNR (dB)', 'ns_eval/psnr', 3), ('SSIM', 'ns_eval/ssim', 4), ('LPIPS-AlexNet', 'ns_eval/lpips', 4), ('fps', 'ns_eval/fps', 1)]
CHECKS = [('C13: unified − ns-eval PSNR (dB)', 'psnr_unified_minus_ns_eval_dB', 4), ('C16: median rendered / median GT', 'depth_median_ratio_pooled', 3),
          ('C17: small-transform render, mean PSNR (dB)', 'identity_check/small_transform_psnr_vs_none/mean', 1)]


def f(x, nd, sign=False):
    s = ('{:+,.%df}' if sign else '{:,.%df}') % nd
    out = s.format(x)
    return out.replace('-', '−')


def values_table(rows):
    lines = ['| | B0 | B0b | B1 |', '|---|---|---|---|']
    for lab, p, nd in rows:
        lines.append('| %s | %s | %s | %s |' % (lab, *(f(g(S[r], p), nd) for r in RUNS)))
    return lines


def diff_table(rows):
    lines = ['| | ε = B0b − B0 (one rerun) | B1 − B0 |', '|---|---|---|']
    for lab, p, nd in rows:
        b0, bb, b1 = (g(S[r], p) for r in RUNS)
        lines.append('| %s | %s | %s |' % (lab, f(bb - b0, nd, True), f(b1 - b0, nd, True)))
    return lines


def tables():
    t = {}
    t['render'] = values_table(RENDER)
    t['render_diff'] = diff_table(RENDER)
    t['depth'] = values_table(DEPTH + DEPTH_CTX)
    t['depth_diff'] = diff_table(DEPTH + DEPTH_CTX[2:])
    t['cost'] = values_table(COST)
    t['cost_diff'] = diff_table(COST)
    t['nseval'] = values_table(NSEVAL)
    t['checks'] = values_table(CHECKS)
    wm = S['B1_A']['b1_checks']['window_means']
    t['b1_loss'] = ['| | value |', '|---|---|',
                    '| depth_loss mean, steps %d–%d | %s |' % (wm['early_steps'][0], wm['early_steps'][1] - 1, f(wm['early_mean'], 4)),
                    '| depth_loss mean, steps %s–%s | %s |' % (f(wm['late_steps'][0], 0), f(wm['late_steps'][1] - 1, 0), f(wm['late_mean'], 4)),
                    '| G1: step-0 main_loss, B1 vs reference, absolute difference | %s |' % ('%.1e' % S['B1_A']['b1_checks']['g1']['abs_diff']).replace('e-0', 'e-')]
    return t


if __name__ == '__main__':
    for k, v in tables().items():
        print('## ' + k)
        print('\n'.join(v))
        print()
