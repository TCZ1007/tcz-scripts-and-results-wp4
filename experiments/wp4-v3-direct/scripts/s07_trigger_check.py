"""s07: independent recomputation of the k4/k5 trigger (DECISIONS N14), without the scorer's outputs.

    python s07_trigger_check.py      -> outputs/exp2/trigger_check.json ; exit 0 if it agrees with trigger.json, 1 if not

Reads each k3 cf / cl run's delivered training cameras (<run>/delivery/cameras_final.npz c2w_metric_cv, its sha256
checked against delivery.json) and the reference training trajectory G_train of the N cell's scoring package
(data/pkg/<scene>/<n cell>/score/heldout.npz, sha256 checked against score_pkg.json); training names must match. The
centre RMSE over frames 1..n-1 is computed here with numpy only (own code, no bundle import), then the rule of N14.
Agreement = same trigger, same scene signs, every number within 1e-9 cm of trigger.json.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s07_runs as RL  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT, PKG = WS / "outputs", WS / "data" / "pkg"
TOL = 1e-9


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def centre_rmse_1on(rid, scene):
    rd = OUT / scene / "runs" / rid
    meta = json.load(open(rd / "run_meta.json"))
    dv = json.load(open(rd / "delivery.json"))
    f = rd / "delivery" / "cameras_final.npz"
    assert sha(f) == dv["cameras_final_npz_sha256"], "cameras_final.npz changed since delivery"
    z = np.load(str(f), allow_pickle=False)
    P = np.asarray(z["c2w_metric_cv"], dtype=np.float64)
    names = [os.path.basename(str(x)) for x in z["names"]]
    sd = PKG / scene / meta["n_cell"] / "score"
    doc = json.load(open(sd / "score_pkg.json"))
    assert sha(sd / "heldout.npz") == doc["heldout_npz_sha256"], "heldout.npz changed"
    h = np.load(str(sd / "heldout.npz"), allow_pickle=False)
    G = np.asarray(h["G_train"], dtype=np.float64)
    gn = [os.path.basename(str(x)) for x in h["names_train"]]
    assert names == gn, "training names differ"
    d = P[1:, :3, 3] - G[1:, :3, 3]
    return float(np.sqrt((d * d).sum(axis=1).mean()) * 100.0)


def main():
    res = {"code": "scripts/s07_trigger_check.py", "per_scene": {}}
    for s in RL.SCENES:
        rows = []
        for ck in RL.NOISY:
            cf, cl = RL.run_id(s, ck, 3, "cf"), RL.run_id(s, ck, 3, "cl")
            a, b = centre_rmse_1on(cf, s), centre_rmse_1on(cl, s)
            rows.append({"cond": ck, "cf": a, "cl": b, "cl_minus_cf_cm": b - a})
        delta = float(np.mean([r["cl_minus_cf_cm"] for r in rows]))
        res["per_scene"][s] = {"pairs": rows, "delta_cm": delta, "sign": int(np.sign(delta))}
    a, b = res["per_scene"]["fr1"]["sign"], res["per_scene"]["fr3"]["sign"]
    res["trigger"] = bool(a == b and a != 0)
    prim = json.load(open(OUT / "exp2" / "trigger.json"))
    diffs = []
    for s in RL.SCENES:
        diffs.append(abs(prim["per_scene"][s]["delta_cm"] - res["per_scene"][s]["delta_cm"]))
        for p, q in zip(prim["per_scene"][s]["pairs"], res["per_scene"][s]["pairs"]):
            diffs += [abs(p["cf_centre_rmse_cm_frames_1_on"] - q["cf"]), abs(p["cl_centre_rmse_cm_frames_1_on"] - q["cl"])]
    res["agree"] = {"trigger": prim["trigger"] == res["trigger"],
                    "signs": all(prim["per_scene"][s]["sign"] == res["per_scene"][s]["sign"] for s in RL.SCENES),
                    "max_abs_diff_cm": max(diffs), "tolerance_cm": TOL}
    res["agree"]["pass"] = res["agree"]["trigger"] and res["agree"]["signs"] and max(diffs) <= TOL
    res["trigger_json_sha256"] = sha(OUT / "exp2" / "trigger.json")
    res["time"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(OUT / "exp2" / "trigger_check.json", "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print("trigger check: %s (independent trigger %s, Delta fr1 %.6f, fr3 %.6f cm, max diff %.2e)" % (
        "AGREE" if res["agree"]["pass"] else "DISAGREE", res["trigger"], res["per_scene"]["fr1"]["delta_cm"],
        res["per_scene"]["fr3"]["delta_cm"], max(diffs)))
    return 0 if res["agree"]["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
