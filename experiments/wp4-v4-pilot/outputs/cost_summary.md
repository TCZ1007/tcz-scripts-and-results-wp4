# Computational cost (round 4; median [min–max], seconds unless stated)

Only runs made one at a time (no parallel jobs). Machine: RTX 5070 Ti Laptop 12 GB, 24 logical CPUs (WSL).
Training: 30,000 steps of splatfacto, cameras frozen; the solve runs once per trajectory before training.

| | item | fr1 | fr3 |
|---|---|---|---|
| CPU | B3 solve, jitter found (B1 pose graph) | 32.0 [31.3–32.2] (n=6) | 27.8 [27.4–28.4] (n=6) |
| CPU | B3 solve, no jitter (Y = X) | 31.6 [28.3–32.1] (n=10) | 27.5 [26.3–28.0] (n=10) |
| CPU | Robust solve (round 3) | 33.7 [32.9–34.1] (n=6) | 30.7 [29.3–32.3] (n=6) |
| CPU | E1 solve (pilot k3) | 223.5 [111.8–257.4] (n=4) | 131.6 [80.0–140.4] (n=4) |
| CPU | E1 loop-match cache, first build (pilot k3) | 52.6 [26.4–56.0] (n=4) | 43.2 [28.9–45.0] (n=4) |
| CPU | SIFT match cache, first build (shared by all methods) | 9.5 [9.1–9.5] (n=16) | 10.6 [7.8–10.6] (n=16) |
| GPU | X (plain) training — wall s | 394.6 [349.6–412.4] (n=16) | 387.9 [360.2–408.6] (n=16) |
| GPU | X (plain) training — peak reserved MB | 1064.0 [976.0–1388.0] (n=16) | 1094.0 [1002.0–1158.0] (n=16) |
| GPU | B3 / Robust training (Y packages) — wall s | 401.2 [396.0–412.8] (n=12) | 394.8 [389.7–408.5] (n=12) |
| GPU | B3 / Robust training (Y packages) — peak reserved MB | 1063.0 [1030.0–1110.0] (n=12) | 1130.0 [1088.0–1192.0] (n=12) |
| GPU | Frozen training (per-image gain) — wall s | 430.9 [415.4–432.9] (n=4) | 460.9 [416.6–501.5] (n=4) |
| GPU | Frozen training (per-image gain) — peak reserved MB | 1070.0 [1036.0–1106.0] (n=4) | 1096.0 [1016.0–1148.0] (n=4) |
| GPU | E1 training (pilot k3) — wall s | 423.6 [423.6–423.6] (n=1) | 415.9 [415.9–415.9] (n=1) |
| GPU | E1 training (pilot k3) — peak reserved MB | 1096.0 [1096.0–1096.0] (n=1) | 1070.0 [1070.0–1070.0] (n=1) |
| GPU | Scoring, val views (pilot k3) | 11.0 [9.5–14.2] (n=4) | 9.9 [9.3–10.8] (n=4) |

B3 adds one CPU solve (about 30 s, of which the SIFT match cache is about 10 s and is shared) to a training of about 6–7 minutes; when no jitter is found the solve still runs but the map is the plain one.
