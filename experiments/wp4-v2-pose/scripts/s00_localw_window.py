#!/usr/bin/env python
"""s00: width of the round-1 localw window per scene (protocol.local_window_sigma) and the effective number of training
images it averages per val view (1 / sum w^2).  Read-only; run with the nerfstudio_wp2 python (needs numpy)."""
import json
import numpy as np

for sc in ("fr1_desk", "fr3_long_office_household"):
    S = json.load(open("/home/ryan/ws/vamr/wp2v2/data/%s/split.json" % sc))
    tt = np.array(sorted(float(f["rgb_ts"]) for f in S["frames"] if f["split"] == "train"))
    th = np.array(sorted(float(f["rgb_ts"]) for f in S["frames"] if f["split"] == "val"))
    sig = min(2 * float(np.median(np.diff(tt))), 0.7)          # = protocol.local_window_sigma
    ne = []
    for t in th:
        d2 = ((tt - t) / sig) ** 2
        w = np.exp(-0.5 * (d2 - d2.min()))
        w /= w.sum()
        ne.append(1 / np.sum(w * w))
    print("%s: n_train %d, n_val %d, median train spacing %.4f s, sigma %.4f s, effective n per val view median %.2f "
          "(min %.2f, max %.2f)" % (sc, len(tt), len(th), np.median(np.diff(tt)), sig, np.median(ne), min(ne), max(ne)))
