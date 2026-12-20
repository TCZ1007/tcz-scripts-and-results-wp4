# R0 report (s05; DECISIONS N9, report-only; K4 blocking)

Generated 2026-12-17 00:03 CET by `scripts/s05_post.py r0` from `outputs/<scene>/runs/<run>/eval_v3/val_*.json` (v3) and `wp4v2/outputs/<scene>/runs/<cell>_k1_H/eval_v2/val_summary.json` (v2). Tolerances: |dP00| <= 0.20 dB (fr1) / 0.35 dB (fr3), |d aligned ATE| <= 0.2 cm, |d coverage| <= 1 pp. v2 same-cell rerun spread: 0.263 dB / 0.320 cm.

| Run | P00 v3 / v2 (dB) | dP00 | ATE v3 / v2 (cm) | dATE | cov v3 / v2 | dcov (pp) | within | U PSNR v3 | K4 / dT, ds |
|---|---|---:|---|---:|---|---:|---|---:|---|
| fr1_clean_k1_nf_r0 | 18.499 / 18.520 | -0.021 | 1.111 / 1.106 | +0.005 | 1.0000 / 1.0000 | -0.00 | P00:yes aligned:yes coverage:yes | 16.574 | T, s bitwise = norm.json: True |
| fr1_pose_trans_7p46cm_k1_nf_r0 | 18.195 / 18.228 | -0.033 | 1.577 / 1.600 | -0.024 | 1.0000 / 1.0000 | -0.00 | P00:yes aligned:yes coverage:yes | 13.972 | dT max 0.00275, ds -0.0419 (rel -5.43e-02) |
| fr3_clean_k1_nf_r0 | 19.761 / 19.796 | -0.035 | 1.712 / 1.625 | +0.086 | 1.0000 / 1.0000 | +0.00 | P00:yes aligned:yes coverage:yes | 17.573 | T, s bitwise = norm.json: True |
| fr3_pose_trans_12p6cm_k1_nf_r0 | 17.099 / 16.488 | +0.611 | 4.399 / 4.651 | -0.251 | 1.0000 / 1.0000 | +0.00 | P00:NO aligned:NO coverage:yes | 16.236 | dT max 0.00559, ds -0.00224 (rel -5.99e-03) |

K4 (Clean bitwise, blocking): {'fr1_clean_k1_nf_r0': True, 'fr3_clean_k1_nf_r0': True}

