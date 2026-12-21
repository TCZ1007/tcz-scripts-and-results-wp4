# P2 decision (FROZEN_RULES_v4_pose.md section 9, N only)

| run | PSNR N (dB) | I | S | I-inj |
|---|---|---|---|---|
| fr1|mixed robust | 18.17 | - | - | - |
| fr1|mixed b3 | 18.75 | - | - | - |
| fr3|mixed robust | 19.80 | - | - | - |
| fr3|mixed b3 | 20.33 | - | - | - |

I, S, I-inj: extra scores (9.2), never used to decide.

```
{
 "group": "P2",
 "rule": "FROZEN_RULES_v4_pose.md 9.3-9.6 (N only)",
 "k": 3,
 "thresholds_db": [
  0.5,
  -0.3
 ],
 "E_star": "plain",
 "methods": {
  "base": "plain",
  "robust": "robust_plain",
  "b3": "b3_plain",
  "e1": "e1_plain"
 },
 "delta_mixed_b3_minus_robust": {
  "fr1": 0.5829705132378464,
  "fr3": 0.5357109192878973
 },
 "verdict": "adopt",
 "pose_method": "B3",
 "note": ""
}
```
