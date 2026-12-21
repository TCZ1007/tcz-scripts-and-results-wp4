# P3a decision (FROZEN_RULES_v4_pose.md section 9, N only)

| run | PSNR N (dB) | I | S | I-inj |
|---|---|---|---|---|
| fr1|clean b3 | 22.34 | - | - | - |
| fr1|clean e1 | 22.04 | - | - | - |
| fr3|clean b3 | 23.25 | - | - | - |
| fr3|clean e1 | 22.49 | - | - | - |

I, S, I-inj: extra scores (9.2), never used to decide.

```
{
 "group": "P3a",
 "rule": "FROZEN_RULES_v4_pose.md 9.3-9.6 (N only)",
 "k": 3,
 "thresholds_db": [
  0.5,
  -0.3
 ],
 "E_star": "plain",
 "delta_clean_e1_minus_b3": {
  "fr1": -0.29424746831258375,
  "fr3": -0.7683602609942035
 },
 "clean_keeps": false,
 "run_P3b": false,
 "verdict": "E1 rejected (Clean not kept); P3b not run"
}
```
