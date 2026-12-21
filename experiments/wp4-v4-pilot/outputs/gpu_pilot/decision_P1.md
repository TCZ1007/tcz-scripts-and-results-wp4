# P1 decision (FROZEN_RULES_v4_pose.md section 9, N only)

| run | PSNR N (dB) | I | S | I-inj |
|---|---|---|---|---|
| fr1|clean|plain | 22.34 | - | - | - |
| fr1|clean|frozen | 20.73 | 22.57 | 22.55 | 22.57 |
| fr1|exposure|plain | 20.48 | - | - | - |
| fr1|exposure|frozen | 20.59 | 17.04 | 20.40 | 22.43 |
| fr3|clean|plain | 23.25 | - | - | - |
| fr3|clean|frozen | 21.66 | 23.63 | 23.63 | 23.63 |
| fr3|exposure|plain | 19.71 | - | - | - |
| fr3|exposure|frozen | 21.61 | 18.29 | 21.61 | 23.40 |

I, S, I-inj: extra scores (9.2), never used to decide.

```
{
 "group": "P1",
 "rule": "FROZEN_RULES_v4_pose.md 9.3-9.6 (N only)",
 "k": 3,
 "thresholds_db": [
  0.5,
  -0.3
 ],
 "delta_exposure": {
  "fr1": 0.10426643159654247,
  "fr3": 1.896968872316421
 },
 "delta_clean": {
  "fr1": -1.606122705671524,
  "fr3": -1.5948648760395656
 },
 "exposure_term": "inconclusive",
 "clean_keeps": false,
 "verdict": "reject",
 "E_star": "plain",
 "formal": "no exposure correction in the formal experiment; Frozen reported as a negative result"
}
```
